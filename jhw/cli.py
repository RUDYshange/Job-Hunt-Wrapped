"""Command line: jhw scan | stats | render | demo"""
from __future__ import annotations

import argparse
import json
from datetime import date
from importlib import resources
from pathlib import Path


def cmd_scan(a):
    from .classify import classify, dedupe
    from .gmail_client import connect, fetch
    from .stats import write_events

    start = a.compare or a.year
    end = a.until or f"{a.year}-12-31"
    before = date.fromisoformat(end).toordinal() + 1
    before = date.fromordinal(before).strftime("%Y/%m/%d")
    print(f"Connecting to Gmail (read-only)...")
    svc = connect(a.credentials, a.token)
    print(f"Searching {start}/01/01 to {end}...")
    emails = fetch(svc, f"{start}/01/01", before)
    events = dedupe([e for e in (classify(m) for m in emails) if e])
    Path(a.events).parent.mkdir(parents=True, exist_ok=True)
    write_events(a.events, [e.as_row() for e in events])
    kinds = {k: sum(1 for e in events if e.kind == k) for k in ("application", "rejection", "offer")}
    print(f"Found {len(emails)} candidate emails -> {kinds}. Saved to {a.events}")
    print("Check that file (fix or delete any wrong rows), then run: jhw stats")
    if a.all:
        cmd_stats(a)


def cmd_stats(a):
    from .stats import compute, read_events

    stats = compute(read_events(a.events), a.year, a.compare, a.until, a.name)
    Path(a.stats).parent.mkdir(parents=True, exist_ok=True)
    Path(a.stats).write_text(json.dumps(stats, indent=2))
    y = stats["years"][str(a.year)]
    print(f"{a.year}: {y['applications']} applications, {y['rejections']} rejections, {y['offers']} offers. Saved to {a.stats}")
    if getattr(a, "all", False):
        cmd_render(a)


def cmd_render(a):
    from .render import render

    stats = json.loads(Path(a.stats).read_text())
    for f in render(stats, a.out, fps=a.fps, video=not a.no_video, pdf=not a.no_pdf):
        print("made", f)


def cmd_demo(a):
    from .render import render

    stats = json.loads(resources.files("jhw").joinpath("sample/sample_stats.json").read_text())
    for f in render(stats, a.out, fps=a.fps, video=not a.no_video, pdf=not a.no_pdf, basename="demo"):
        print("made", f)


def main(argv=None):
    p = argparse.ArgumentParser(prog="jhw", description="Job Hunt Wrapped: your job search as a year-end reel.")
    sub = p.add_subparsers(dest="cmd", required=True)
    this_year = date.today().year

    def common(sp):
        sp.add_argument("--year", type=int, default=this_year, help="year to wrap (default: this year)")
        sp.add_argument("--compare", type=int, default=this_year - 1, help="year to compare with (0 to skip)")
        sp.add_argument("--until", help="last date counted, YYYY-MM-DD (default: end of year)")
        sp.add_argument("--name", default="", help="name for the title slide (default: 'My')")
        sp.add_argument("--events", default="data/events.csv")
        sp.add_argument("--stats", default="data/stats.json")

    def out_opts(sp):
        sp.add_argument("--out", default="output")
        sp.add_argument("--fps", type=int, default=30)
        sp.add_argument("--no-video", action="store_true")
        sp.add_argument("--no-pdf", action="store_true")

    s = sub.add_parser("scan", help="read Gmail (read-only) and save classified events to CSV")
    common(s); out_opts(s)
    s.add_argument("--credentials", default="credentials.json")
    s.add_argument("--token", default="token.json")
    s.add_argument("--all", action="store_true", help="also compute stats and render in one go")
    s.set_defaults(func=cmd_scan)

    s = sub.add_parser("stats", help="count events.csv into stats.json")
    common(s); out_opts(s)
    s.add_argument("--all", action="store_true", help="also render")
    s.set_defaults(func=cmd_stats)

    s = sub.add_parser("render", help="make the MP4 and PDF from stats.json")
    s.add_argument("--stats", default="data/stats.json"); out_opts(s)
    s.set_defaults(func=cmd_render)

    s = sub.add_parser("demo", help="render the reel from built-in sample data")
    out_opts(s)
    s.set_defaults(func=cmd_demo)

    a = p.parse_args(argv)
    if getattr(a, "compare", None) == 0:
        a.compare = None
    a.func(a)


if __name__ == "__main__":
    main()
