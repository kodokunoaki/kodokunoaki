"""Refresh the illustrated calendar from GitHub's signed-out contribution grid."""
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
CALENDAR = ROOT / "assets/public-calendar.svg"
URL = "https://github.com/users/kodokunoaki/contributions"
SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", XLINK)
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


class CalendarDays(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag != "td" or "data-date" not in a:
            return
        day = date.fromisoformat(a["data-date"])
        level = int(a["data-level"])
        if day in self.days or level not in range(5):
            raise ValueError(f"Invalid or duplicate contribution cell for {day}")
        self.days[day] = level


def parse(html, today):
    parser = CalendarDays()
    parser.feed(html)
    days = dict(sorted(parser.days.items()))
    if not 364 <= len(days) <= 375:
        raise ValueError("GitHub did not return a full contribution year")
    first, last = min(days), max(days)
    if (last-first).days + 1 != len(days) or not 0 <= (today-last).days <= 1:
        raise ValueError("GitHub returned an incomplete or stale contribution grid")
    return days


def render(source, days):
    svg = ET.fromstring(source)
    pen = svg.find(".//*[@id='activity-days']")
    pen.clear()
    pen.set("id", "activity-days")
    labels = svg.find(".//*[@id='activity-labels']")
    labels.clear()
    labels.set("id", "activity-labels")
    widths = {g.get("id"): int(g.get("data-advance")) for g in svg.iter() if g.get("data-advance")}
    units = int(svg.find(".//*[@id='activity-font']").get("data-units"))
    def label(value, x, y, size):
        group = ET.SubElement(labels, f"{{{SVG}}}g", {"aria-label": value, "fill": "#171717",
            "transform": f"translate({x:.2f} {y}) scale({size/units:g} {-size/units:g})"})
        advance = 0
        for ch in value:
            glyph = f"activity-char-{ord(ch)}"
            if ch != " ":
                ET.SubElement(group, f"{{{SVG}}}use", {f"{{{XLINK}}}href": "#" + glyph, "x": str(advance)})
            advance += widths[glyph]

    first, last = min(days), max(days)
    week_start = first - timedelta(days=(first.weekday()+1) % 7)
    for day, level in sorted(days.items()):
        col, row = divmod((day-week_start).days, 7)
        # The marks and the paper ruling share the same one-square coordinate system.
        x, y = 11 + col, 8 + row
        if day.day == 1:
            label(MONTHS[day.month-1], x * 13.35, 99, 13)
        # A date keeps the same pencil strokes when the calendar rolls forward.
        mark = f"#lvl-{level}-{day.toordinal() % 3}" if level else "#lvl-0"
        ET.SubElement(pen, f"{{{SVG}}}use", {"data-date": day.isoformat(), "data-level": str(level),
            "x": str(x), "y": str(y), f"{{{XLINK}}}href": mark})
    def fmt(day):
        return f"{day.day:02} {MONTHS[day.month-1]} {day.year}"
    label(f"{fmt(first)} - {fmt(last)}", 114, 238.84, 14)
    svg.find(f"{{{SVG}}}title").text = "GitHub contributions for kodokunoaki"
    svg.find(f"{{{SVG}}}desc").text = (f"Public contribution levels from {first} through {last}. "
        f"{sum(level > 0 for level in days.values())} days with visible activity. "
        "Darker pencil hatching indicates a higher daily contribution level.")
    return ET.tostring(svg, encoding="utf-8")


def main():
    request = Request(URL, headers={"User-Agent": "kodokunoaki-profile-calendar", "Accept": "text/html"})
    with urlopen(request, timeout=30) as response:
        days = parse(response.read().decode("utf-8"), datetime.now(timezone.utc).date())
    current = CALENDAR.read_bytes()
    updated = render(current, days)
    if updated != current:
        pending = CALENDAR.with_suffix(".tmp")
        pending.write_bytes(updated)
        pending.replace(CALENDAR)
    print(f"Verified {len(days)} calendar days through {max(days)}.")


if __name__ == "__main__":
    main()
