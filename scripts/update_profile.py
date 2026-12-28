"""Refresh the profile from GitHub's public stats with the workflow token."""

import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from weeks import chart_alt, render_weeks

ROOT = Path(__file__).resolve().parents[1]
QUERY = """
query Profile($start: DateTime!, $end: DateTime!) {
  repository(owner: "jesdga95", name: "basalt") { stargazerCount }
  search(type: ISSUE, first: 1,
         query: "repo:jesdga95/basalt is:pr is:merged author:BenJoang") { issueCount }
  user(login: "BenJoang") {
    contributionsCollection(from: $start, to: $end) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


def fetch_stats(now):
    # Match GitHub's Sunday-based weeks: 26 full weeks and this week to date.
    today = now.date()
    start = today - timedelta(weeks=26, days=(today.weekday() + 1) % 7)
    variables = {"start": f"{start}T00:00:00Z", "end": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
    request = Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                 "Content-Type": "application/json", "User-Agent": "BenJoang-profile"},
    )
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise ValueError([error["message"] for error in result["errors"]])

    data = result["data"]
    stars = data["repository"]["stargazerCount"]
    merged = data["search"]["issueCount"]
    # Both counters already have a nonzero history. Don't publish empty API results.
    if not all(type(n) is int and n > 0 for n in (stars, merged)):
        raise ValueError("Missing Basalt statistics")
    calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
    daily = {}
    for week in calendar["weeks"]:
        for item in week["contributionDays"]:
            day = date.fromisoformat(item["date"])
            if start <= day <= today:
                daily[day] = item["contributionCount"]
    if len(daily) != (today - start).days + 1 or any(
        type(n) is not int or n < 0 for n in daily.values()
    ):
        raise ValueError("Incomplete contribution calendar")
    return stars, merged, daily


def replace(text, pattern, value, expected=1):
    updated, count = re.subn(pattern, lambda _: value, text)
    if count != expected:
        raise ValueError(f"Expected {expected} matches for {pattern!r}, found {count}")
    return updated


def refresh(root, stars, merged, daily):
    start, end = min(daily), max(daily)
    alt = chart_alt(daily)
    print(f"Basalt: {stars:,} stars, {merged} merged PRs. {alt}")

    def update_counts(text, copies):
        text = replace(text, r"(?<=jesdga95/basalt · )[\d,]+ stars",
                       f"{stars:,} stars", copies)
        return replace(text, r"[\d,]+ PRs merged · \d{4}-\d{2}-\d{2}",
                       f"{merged:,} PRs merged · {end}", copies)

    readme = root / "README.md"
    md = update_counts(readme.read_text(encoding="utf-8"), 1)
    md = replace(md, r'(?<=<img src="\./assets/weeks-light\.svg" alt=")[^"]+', alt)
    md = replace(md, r"(?<=BenJoang\?tab=overview)&amp;from=[\d-]+&amp;to=[\d-]+",
                 f"&amp;from={start}&amp;to={end}")
    outputs = {readme: md}
    for mobile in (False, True):
        for dark in (False, True):
            suffix = ("mobile-" if mobile else "") + ("dark" if dark else "light") + ".svg"
            card = root / "assets" / f"basalt-{suffix}"
            svg = update_counts(card.read_text(encoding="utf-8"), 2)
            svg = replace(svg, r"(?<=>)[\d,]+(?=</text>)", f"{stars:,}")
            outputs[card] = replace(svg, r"(?<=>)[\d,]+ PRs merged(?=</text>)",
                                    f"{merged:,} PRs merged")
            chart = root / "assets" / f"weeks-{suffix}"
            outputs[chart] = render_weeks(daily, mobile=mobile, dark=dark)

    # Validate every variant before writing. Preserve existing line endings.
    for path, text in outputs.items():
        if path.suffix == ".svg":
            ET.fromstring(text)
    for path, text in outputs.items():
        original = path.read_bytes()
        updated = text.encode("utf-8")
        if b"\r\n" in original:
            updated = updated.replace(b"\n", b"\r\n")
        if original != updated:
            path.write_bytes(updated)


if __name__ == "__main__":
    for delay in (0, 10, 30):
        time.sleep(delay)
        try:
            stats = fetch_stats(datetime.now(timezone.utc))
            break
        except (OSError, ValueError, KeyError, TypeError) as exc:
            if delay == 30:
                raise
            print(f"Retrying GitHub query: {exc}")
    refresh(ROOT, *stats)
