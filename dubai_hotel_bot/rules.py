"""Filter, breakfast rule, dedupe and alert logic. Pure functions, unit-tested."""
from . import config as C
from .models import HotelResult, Offer, OK


def usable(o: Offer) -> bool:
    return o.dates_confirmed and o.total_3n_cad is not None


def cheapest(h: HotelResult, room_type: str) -> Offer | None:
    cands = [o for o in h.offers if o.room_type == room_type and usable(o)]
    if not cands:
        return None
    # Prefer prices that state taxes are included; compare like with like.
    with_tax = [o for o in cands if o.taxes_included]
    pool = with_tax or cands
    return min(pool, key=lambda o: o.total_3n_cad)


def location_ok(h: HotelResult) -> bool | None:
    walk = h.walk_min is not None and h.walk_min <= C.MAX_WALK_MIN
    metro = h.metro_min is not None and h.metro_min <= C.MAX_METRO_MIN
    if walk or metro:
        return True
    if h.walk_min is None and h.metro_min is None:
        return None
    return False


def qualification(h: HotelResult) -> tuple[bool, list[str], list[str]]:
    """Return (qualifies, fail_reasons, unverified_items)."""
    fails, unv = [], []
    if h.is_benchmark:
        fails.append("benchmark only")
    if h.star_rating is None:
        unv.append("star class")
    elif h.star_rating < C.MIN_STARS:
        fails.append(f"{h.star_rating}-star < {C.MIN_STARS:g}")
    if h.google_review_count is None:
        unv.append("Google review count")
    elif h.google_review_count < C.MIN_GOOGLE_REVIEWS:
        fails.append(f"{h.google_review_count} Google reviews < {C.MIN_GOOGLE_REVIEWS}")
    loc = location_ok(h)
    if loc is None:
        unv.append("walk/metro time")
    elif loc is False:
        fails.append(f"walk {fmt_min(h.walk_min)} > {C.MAX_WALK_MIN} and metro {fmt_min(h.metro_min)} > {C.MAX_METRO_MIN}")
    return (not fails and not unv), fails, unv


def location_fails(h: HotelResult) -> bool:
    return location_ok(h) is False


def breakfast_premium(ro: Offer | None, bf: Offer | None) -> float | None:
    if ro and bf and ro.nightly_cad is not None and bf.nightly_cad is not None:
        return round(bf.nightly_cad - ro.nightly_cad, 2)
    return None


def breakfast_verdict(prem: float | None) -> str:
    if prem is None:
        return "n/a"
    if prem <= C.BREAKFAST_OK_PREMIUM_CAD:
        return "good pick (breakfast)"
    return f"premium ${prem:.0f}/night > ${C.BREAKFAST_OK_PREMIUM_CAD:.0f} — prefer room-only"


def fmt_min(m):
    return f"{m} min" if m is not None else "unverified"


def offer_key(hotel: str, o: Offer) -> str:
    return f"{hotel}|{o.seller}|{o.room_type}"


def dedupe_offers(offers: list[Offer]) -> list[Offer]:
    """Same seller + same room type = one record (keep cheapest usable)."""
    best: dict[tuple, Offer] = {}
    for o in offers:
        k = (o.seller, o.room_type)
        cur = best.get(k)
        if cur is None:
            best[k] = o
        elif usable(o) and (not usable(cur) or o.total_3n_cad < cur.total_3n_cad):
            best[k] = o
    return list(best.values())


def evaluate_alerts(results: list[HotelResult], state: dict) -> list[dict]:
    """Mutates state. Returns alert items. Silent when nothing new."""
    alerted = state.setdefault("last_alerted", {})       # key -> nightly_cad
    ever_q = set(state.setdefault("ever_qualified_under_100", []))
    out = []
    for h in results:
        ok, _, _ = qualification(h)
        if not ok:
            continue
        for rt in ("room_only", "breakfast"):
            o = cheapest(h, rt)
            if not o or o.nightly_cad is None:
                continue
            key = offer_key(h.name, o)
            last = alerted.get(key)
            reason = None
            if o.nightly_cad < C.ALERT_NIGHTLY_CAD:
                if h.name not in ever_q:
                    reason = "NEW hotel first qualifies under $100/night"
                elif last is None:
                    reason = "dropped below $100/night"
                elif o.nightly_cad <= last * (1 - C.DROP_ALERT_PCT):
                    reason = f"dropped {100 * (1 - o.nightly_cad / last):.1f}% from last alert ${last:.2f}"
            elif last is not None and o.nightly_cad <= last * (1 - C.DROP_ALERT_PCT):
                reason = f"dropped {100 * (1 - o.nightly_cad / last):.1f}% from last alert ${last:.2f}"
            if reason:
                out.append({"hotel": h.name, "room_type": rt, "seller": o.seller,
                            "nightly_cad": o.nightly_cad, "reason": reason})
                alerted[key] = o.nightly_cad
                if o.nightly_cad < C.ALERT_NIGHTLY_CAD:
                    ever_q.add(h.name)
    state["ever_qualified_under_100"] = sorted(ever_q)
    return out


def build_record(h: HotelResult, checked_at: str) -> dict:
    ro, bf = cheapest(h, "room_only"), cheapest(h, "breakfast")
    prem = breakfast_premium(ro, bf)
    ok, fails, unv = qualification(h)
    pick = min([x for x in (ro, bf) if x], key=lambda o: o.total_3n_cad, default=None)
    return {
        "date_checked": checked_at,
        "stay": f"{C.CHECK_IN.isoformat()} to {C.CHECK_OUT.isoformat()}, {C.NIGHTS} nights, "
                f"{C.ADULTS} adults, {C.ROOMS} room",
        "hotel_name": h.name,
        "star_rating": h.star_rating,
        "google_rating": h.google_rating,
        "google_review_count": h.google_review_count,
        "walk_minutes_to_burj_khalifa_dubai_mall": h.walk_min,
        "metro_minutes_to_burj_khalifa_dubai_mall_station": h.metro_min,
        "seller": pick.seller if pick else None,
        "seller_room_only": ro.seller if ro else None,
        "seller_breakfast": bf.seller if bf else None,
        "room_only_nightly_cad": ro.nightly_cad if ro else None,
        "room_only_total_3n_cad": ro.total_3n_cad if ro else None,
        "breakfast_nightly_cad": bf.nightly_cad if bf else None,
        "breakfast_total_3n_cad": bf.total_3n_cad if bf else None,
        "breakfast_premium_per_night_cad": prem,
        "currency_as_shown": (ro or bf).currency_as_shown if (ro or bf) else None,
        "taxes_included": {"room_only": ro.taxes_included if ro else None,
                           "breakfast": bf.taxes_included if bf else None},
        "cancellation_terms": {"room_only": ro.cancellation_terms if ro else None,
                               "breakfast": bf.cancellation_terms if bf else None},
        "booking_url": {"room_only": ro.url if ro else None, "breakfast": bf.url if bf else None},
        "qualifies": ok,
        "fail_reasons": fails,
        "unverified": unv,
        "seller_status": h.seller_status,
        "notes": h.notes,
    }
