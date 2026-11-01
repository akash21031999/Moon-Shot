"""Markdown output: ranked alert table + excluded list."""
from . import config as C
from .models import HotelResult
from .rules import (cheapest, breakfast_premium, breakfast_verdict, qualification,
                    location_fails, fmt_min)


def _money(v):
    return f"${v:,.2f}" if v is not None else "—"


def _shown(o):
    if not o:
        return ""
    if o.currency_as_shown and o.currency_as_shown != "CAD":
        return f" (shown {o.currency_as_shown} {o.total_3n_shown:,.0f})"
    return ""


def _tax(o):
    if not o:
        return ""
    return "" if o.taxes_included else " ⚠taxes?"


def _sort_key(h):
    vals = [o.nightly_cad for o in (cheapest(h, "room_only"), cheapest(h, "breakfast")) if o and o.nightly_cad]
    return min(vals) if vals else 1e9


def header(checked_toronto: str, checked_dubai: str) -> str:
    return (f"**Checked:** {checked_toronto} (Toronto) / {checked_dubai} (Dubai)  \n"
            f"**Stay:** Sat {C.CHECK_IN:%b %-d, %Y} → Tue {C.CHECK_OUT:%b %-d, %Y}, {C.NIGHTS} nights, "
            f"{C.ADULTS} adults, {C.ROOMS} room, no children  \n"
            f"**Filter:** ≥{C.MIN_STARS:g}★ class, ≥{C.MIN_GOOGLE_REVIEWS:,} Google reviews, "
            f"walk ≤{C.MAX_WALK_MIN} min OR metro ≤{C.MAX_METRO_MIN} min to Burj Khalifa/Dubai Mall, "
            f"alert < ${C.ALERT_NIGHTLY_CAD:.0f} CAD/night.  \nAll money in CAD.\n")


COLS = ["Hotel", "Stars", "Google rating (reviews)", "Walk", "Metro", "Cheapest seller",
        "Room-only / night", "Room-only 3-night total", "Breakfast / night", "Breakfast 3-night total",
        "Breakfast premium/night", "Under $100/night? (RO / BF)", "Cancellation", "Booking link"]


def table(hotels: list[HotelResult]) -> str:
    lines = ["| " + " | ".join(COLS) + " |", "|" + "---|" * len(COLS)]
    notes = []
    for h in sorted(hotels, key=_sort_key):
        ro, bf = cheapest(h, "room_only"), cheapest(h, "breakfast")
        prem = breakfast_premium(ro, bf)
        sellers = " / ".join(filter(None, [f"RO: {ro.seller}" if ro else "", f"BF: {bf.seller}" if bf else ""])) or "—"
        under = lambda o: ("yes" if o.nightly_cad < C.ALERT_NIGHTLY_CAD else "no") if o else "—"
        canc = " / ".join(filter(None, [f"RO: {ro.cancellation_terms}" if ro else "",
                                        f"BF: {bf.cancellation_terms}" if bf else ""])) or "—"
        links = " ".join(filter(None, [f"[RO]({ro.url})" if ro and ro.url else "",
                                       f"[BF]({bf.url})" if bf and bf.url else ""])) or "—"
        rating = (f"{h.google_rating} ({h.google_review_count:,})" if h.google_rating and h.google_review_count
                  else "unverified")
        lines.append("| " + " | ".join([
            h.name, f"{h.star_rating:g}★" if h.star_rating else "unverified", rating,
            fmt_min(h.walk_min), fmt_min(h.metro_min), sellers,
            _money(ro.nightly_cad if ro else None) + _tax(ro), _money(ro.total_3n_cad if ro else None) + _shown(ro),
            _money(bf.nightly_cad if bf else None) + _tax(bf), _money(bf.total_3n_cad if bf else None) + _shown(bf),
            _money(prem), f"{under(ro)} / {under(bf)}", canc, links]) + " |")
        ok, fails, unv = qualification(h)
        why = (f"qualifies: {h.star_rating:g}★, {h.google_review_count:,} reviews, "
               f"walk {fmt_min(h.walk_min)}, metro {fmt_min(h.metro_min)}" if ok
               else "does not qualify: " + "; ".join(fails + [f"{u} unverified" for u in unv]))
        extra = [f"breakfast: {breakfast_verdict(prem)}"]
        if ro and ro.promo: extra.append(f"promo: {ro.promo}")
        if ro and ro.taxes_included is None: extra.append("room-only taxes/fees not confirmed")
        if bf and bf.taxes_included is None: extra.append("breakfast taxes/fees not confirmed")
        blocked = [s for s, st in h.seller_status.items() if "blocked" in st or "not verified" in st]
        if blocked: extra.append("unverified sellers: " + ", ".join(blocked))
        notes.append(f"- **{h.name}** — {why}. " + "; ".join(extra) + ".")
    return "\n".join(lines) + "\n\n" + "\n".join(notes) + "\n"


def excluded(hotels: list[HotelResult]) -> str:
    rows = [h for h in hotels if location_fails(h) or h.is_benchmark]
    if not rows:
        return "_None._\n"
    out = ["| Hotel | Walk | Metro | Why excluded |", "|---|---|---|---|"]
    for h in rows:
        _, fails, unv = qualification(h)
        out.append(f"| {h.name} | {fmt_min(h.walk_min)} | {fmt_min(h.metro_min)} | "
                   f"{'; '.join(fails + [u + ' unverified' for u in unv])} |")
    return "\n".join(out) + "\n"


def full_report(hotels, alerts, checked_toronto, checked_dubai) -> str:
    q = [h for h in hotels if qualification(h)[0]]
    pending = [h for h in hotels if not qualification(h)[0] and not location_fails(h) and not h.is_benchmark
               and not qualification(h)[1]]
    failed_other = [h for h in hotels if qualification(h)[1] and not location_fails(h) and not h.is_benchmark]
    parts = ["# Dubai hotel price check\n", header(checked_toronto, checked_dubai)]
    if alerts:
        parts.append("## 🔔 Alerts\n" + "\n".join(
            f"- **{a['hotel']}** — {a['room_type'].replace('_', '-')} via {a['seller']}: "
            f"${a['nightly_cad']:.2f}/night — {a['reason']}" for a in alerts) + "\n")
    parts += ["## Qualifying hotels (ranked, cheapest first)\n", table(q) if q else "_None verified yet._\n",
              "## Pending verification (could qualify; data missing)\n", table(pending) if pending else "_None._\n",
              "## Failed star/review filter\n", table(failed_other) if failed_other else "_None._\n",
              "## Excluded by walk/metro filter (and benchmarks)\n", excluded(hotels)]
    return "\n".join(parts)
