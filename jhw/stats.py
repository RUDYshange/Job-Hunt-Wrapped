"""Count events into the numbers the reel shows."""
from __future__ import annotations

import csv
from collections import Counter

from .classify import company_key

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def read_events(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if r.get("kind")]


def write_events(path: str, rows: list[dict]) -> None:
    cols = ["id", "date", "kind", "channel", "company", "subject"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in sorted(rows, key=lambda r: r["date"]):
            w.writerow({c: r.get(c, "") for c in cols})


def compute(events: list[dict], year: int, compare: int | None = None, until: str | None = None,
            name: str = "") -> dict:
    """Stats for `year` (and optionally `compare`).

    A rejection from a company you have no application for that year still means
    you applied, so it adds one application with no month ("implied").
    """
    years = [y for y in (compare, year) if y]
    out = {"name": name, "year": year, "compare": compare, "until": until, "years": {}}
    for y in years:
        ev = [e for e in events if e["date"].startswith(str(y))]
        apps = [e for e in ev if e["kind"] == "application"]
        rej = [e for e in ev if e["kind"] == "rejection"]
        offers = [e for e in ev if e["kind"] == "offer"]
        applied = {company_key(a["company"]) for a in apps} - {""}

        def known(name: str) -> bool:
            k = company_key(name)
            # "fabrikamhr" matches "fabrikam": one name starting with the other counts
            return bool(k) and any(k == a or (min(len(k), len(a)) >= 4 and (k.startswith(a) or a.startswith(k))) for a in applied)

        implied = sum(1 for r in rej if not known(r["company"]))
        total = len(apps) + implied
        monthly = [0] * 12
        for a in apps:
            monthly[int(a["date"][5:7]) - 1] += 1
        channels = Counter(a["channel"] for a in apps)
        if implied:
            channels["Careers site"] += implied
        out["years"][str(y)] = {
            "applications": total,
            "implied": implied,
            "rejections": len(rej),
            "offers": len(offers),
            "no_reply": max(0, total - len(rej) - len(offers)),
            "rejection_rate": round(100 * len(rej) / total) if total else 0,
            "monthly": dict(zip(MONTHS, monthly)),
            "channels": dict(channels.most_common()),
            "offer_list": [{"date": o["date"], "company": o["company"]} for o in offers],
        }
    return out
