"""Generate the profile's light/dark and desktop/mobile contribution charts."""

from datetime import date
from itertools import pairwise


FONT = ("Georgia, 'Times New Roman', 'Songti SC', 'Noto Serif SC', "
        "'Noto Serif CJK SC', STSong, SimSun, serif")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
# Each marker belongs to a specific week, not a fixed position on the curve.
MILESTONES = (
    (date(2026, 7, 13), "魔塔 v1.0.0", "魔塔发布"),
    (date(2026, 12, 7), "Basalt 首批 PR 合并", "Basalt PR"),
)


def _headings(daily: dict[date, int]) -> tuple[str, str]:
    period = f"{min(daily):%Y.%m.%d} – {max(daily):%Y.%m.%d}"
    active = sum(count > 0 for count in daily.values())
    return period, f"{sum(daily.values())} 次贡献 · {active} 个活跃日"


def chart_alt(daily: dict[date, int]) -> str:
    period, summary = _headings(daily)
    return f"{period}，{summary}。GitHub 周贡献曲线。"


def render_weeks(daily: dict[date, int], *, mobile: bool, dark: bool) -> str:
    """Plot consecutive calendar weeks, including the current partial week."""
    days = sorted(daily)
    starts = days[::7]
    totals = [sum(daily[d] for d in days[i:i + 7]) for i in range(0, len(days), 7)]
    ceiling = max(2, max(totals))
    ceiling += ceiling % 2  # keep the midpoint label integral

    if mobile:
        width, height, left, top, bottom = 430, 239, 32, 113, 206
    else:
        width, height, left, top, bottom = 900, 222, 38, 87, 189
    left = max(left, 12 + 9 * len(str(ceiling)))
    right = width - 13
    if dark:
        bg, body, muted, grid = "#0d1117", "#c6d9d4", "#a0b8b5", "#2b3b40"
        line, point, label = "#4cc5ab", "#ff9a5e", "#ffaf7a"
    else:
        bg, body, muted, grid = "#ffffff", "#374e4b", "#586e70", "#d9e6e2"
        line, point, label = "#108873", "#e57442", "#bc572e"

    period, summary = _headings(daily)
    alt = chart_alt(daily)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{alt}">',
        f'<title>{alt}</title>',
        f'<rect width="{width}" height="{height}" fill="{bg}"/>',
    ]

    def text(x, y, value, size, color, anchor="start", italic=False):
        style = ' font-style="italic"' if italic else ""
        svg.append(f'<text x="{round(x, 2)}" y="{round(y, 2)}" text-anchor="{anchor}" '
                   f'font-family="{FONT}" font-size="{size}" fill="{color}"{style}>{value}</text>')

    def stroke(path, color, thickness, dash=""):
        pattern = f'stroke-dasharray="{dash}"' if dash else ""
        svg.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="{thickness}" '
                   f'stroke-linecap="round" {pattern}/>')

    text(6, 31, summary, 20 if mobile else 21, body)
    caption = f"每周贡献   /   {period}"
    if mobile:
        text(6, 57, caption, 15.5, muted)
    else:
        text(width - 6, 31, caption, 17, muted, "end")

    def y_at(count):
        return round(bottom - (bottom - top) * count / ceiling, 2)

    for tick in (0, ceiling // 2, ceiling):
        y = y_at(tick)
        text(left - 9, y + 5, tick, 14, muted, "end", italic=True)
        stroke(f"M{left} {y}H{right}", grid, 1, "3 5" if tick else "")

    # Horizontal Bézier handles keep each segment between its two data values.
    step = (right - left) / (len(totals) - 1)
    points = [(round(left + i * step, 2), y_at(total)) for i, total in enumerate(totals)]
    curve = f"M{points[0][0]} {points[0][1]}"
    for (x0, y0), (x1, y1) in pairwise(points):
        mid = round((x0 + x1) / 2, 2)
        curve += f"C{mid} {y0} {mid} {y1} {x1} {y1}"
    svg.append(f'<defs><linearGradient id="mist" x2="0" y2="1"><stop stop-color="{line}" '
               f'stop-opacity=".32"/><stop offset="1" stop-color="{line}" '
               f'stop-opacity=".035"/></linearGradient></defs>')
    svg.append(f'<path d="{curve}V{bottom}H{left}Z" fill="url(#mist)"/>')
    stroke(curve, line, 2.25)

    # Give the new month priority if a short initial fragment would overlap.
    months = [i for i, start in enumerate(starts) if not i or start.month != starts[i - 1].month]
    for i in months:
        if i == 0 and len(months) > 1 and step * months[1] < 29:
            continue
        x = min(points[i][0], width - 17)
        text(x, height - 9, MONTHS[starts[i].month - 1], 14.4 if mobile else 15.8,
             muted, "middle", italic=True)

    for week, full, short in MILESTONES:
        if not days[0] <= week <= days[-1]:
            continue
        x, y = points[(week - days[0]).days // 7]
        guide = min(y - 22, top - 15)
        stroke(f"M{x} {y}V{guide}", point, 1.3, "2 4")
        svg.append(f'<circle cx="{x}" cy="{y}" r="4.6" fill="{point}" '
                   f'stroke="{bg}" stroke-width="1.8"/>')
        to_right = x < width / 2
        text(x + (9 if to_right else -9), guide + 5, short if mobile else full,
             15.4 if mobile else 16.5, label, "start" if to_right else "end")

    return "\n".join([*svg, "</svg>", ""])
