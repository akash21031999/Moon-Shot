"""SerpApi Google Hotels source (official API; no scraping).

Key from env SERPAPI_KEY only. Free plan = 250 searches/month,
so each run is capped by SERPAPI_DAILY_BUDGET (default 7).
"""
import os
import re

import requests

from .. import config as C
from ..models import HotelResult, Offer, OK, BLOCKED, NOT_FOUND, DATES_UNCONFIRMED

URL = "https://serpapi.com/search.json"
ACCOUNT_URL = "https://serpapi.com/account.json"


class Budget:
    def __init__(self):
        self.left = int(os.environ.get("SERPAPI_DAILY_BUDGET", "7"))
        self.used = 0

    def take(self) -> bool:
        if self.left <= 0:
            return False
        self.left -= 1; self.used += 1
        return True


def key() -> str | None:
    return os.environ.get("SERPAPI_KEY") or None


def account() -> dict:
    """Free call: plan and searches left. Does not use search credits."""
    r = requests.get(ACCOUNT_URL, params={"api_key": key()}, timeout=30)
    r.raise_for_status()
    return r.json()


def _params(**extra) -> dict:
    p = {
        "engine": "google_hotels", "api_key": key(),
        "check_in_date": C.CHECK_IN.isoformat(), "check_out_date": C.CHECK_OUT.isoformat(),
        "adults": C.ADULTS, "children": C.CHILDREN, "currency": "CAD", "gl": "ca", "hl": "en",
    }
    p.update(extra)
    return p


def _get(budget: Budget, **extra) -> dict | None:
    if not key() or not budget.take():
        return None
    r = requests.get(URL, params=_params(**extra), timeout=60)
    if r.status_code in (401, 403, 429):
        return {"__blocked__": r.status_code}
    r.raise_for_status()
    return r.json()


def dates_ok(j: dict) -> bool:
    sp = j.get("search_parameters") or {}
    return sp.get("check_in_date") == C.CHECK_IN.isoformat() and \
        sp.get("check_out_date") == C.CHECK_OUT.isoformat() and \
        str(sp.get("adults", C.ADULTS)) == str(C.ADULTS)


def area_search(budget: Budget, q: str) -> list[dict]:
    """3-5 star hotels, cheapest first. One search credit."""
    j = _get(budget, q=q, hotel_class="3,4,5", sort_by="3")
    if not j or "__blocked__" in j or not dates_ok(j):
        return []
    return [p for p in j.get("properties", []) if p.get("type", "hotel") == "hotel"]


def property_lookup(budget: Budget, name: str, hint: str, token: str | None = None) -> dict | None:
    """Property detail with per-seller prices. One search credit."""
    extra = {"q": f"{name} {hint}"}
    if token:
        extra["property_token"] = token
    return _get(budget, **extra)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def find(props: list[dict], name: str, aliases=()) -> dict | None:
    for p in props:
        pn = _norm(p.get("name"))
        for n in (name, *aliases):
            nn = _norm(n).replace("dubai", "")
            if nn and (nn in pn or pn.replace("dubai", "") in nn):
                return p
    return None


def apply(h: HotelResult, p: dict, confirmed: bool) -> None:
    """Fill facts and offers from a SerpApi property or detail object."""
    if p.get("extracted_hotel_class"):
        h.star_rating = float(p["extracted_hotel_class"]); h.star_source = "Google Hotels (SerpApi)"
    if p.get("overall_rating"):
        h.google_rating = float(p["overall_rating"])
    if p.get("reviews"):
        h.google_review_count = int(p["reviews"])
    if any("breakfast" in a.lower() for a in p.get("amenities", [])):
        h.notes.append("Google lists 'Free breakfast' amenity; confirm per rate on seller.")
    if not confirmed:
        h.seller_status["SerpApi"] = DATES_UNCONFIRMED
        return
    link = p.get("link") or ""
    offers = []
    for src in (p.get("featured_prices") or []) + (p.get("prices") or []):
        seller = src.get("source") or "unknown"
        rooms = src.get("rooms") or [src]
        for rm in rooms:
            total = (rm.get("total_rate") or {}).get("extracted_lowest")
            nightly = (rm.get("rate_per_night") or {}).get("extracted_lowest")
            if total is None and nightly is None:
                continue
            rname = (rm.get("name") or "").lower()
            offers.append(Offer(
                seller=seller,
                room_type="breakfast" if "breakfast" in rname else "room_only",
                currency_as_shown="CAD",
                total_3n_shown=float(total if total is not None else nightly * C.NIGHTS),
                taxes_included=True,  # SerpApi 'lowest' includes taxes/fees; before_taxes_fees is separate
                refundable=True if src.get("free_cancellation") else None,
                cancellation_terms=(f"Free cancellation until {src['free_cancellation_until_date']}"
                                    if src.get("free_cancellation_until_date")
                                    else "Free cancellation" if src.get("free_cancellation") else "unverified"),
                url=rm.get("link") or src.get("link") or link,
                dates_confirmed=True,
            ))
    if not offers and p.get("total_rate", {}).get("extracted_lowest"):
        offers.append(Offer(seller="Google Hotels lowest", room_type="room_only", currency_as_shown="CAD",
                            total_3n_shown=float(p["total_rate"]["extracted_lowest"]), taxes_included=True,
                            url=link, dates_confirmed=True))
    h.offers.extend(offers)
    h.seller_status["SerpApi"] = OK if offers else NOT_FOUND
