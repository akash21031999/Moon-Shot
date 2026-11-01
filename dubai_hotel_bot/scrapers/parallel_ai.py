"""Parallel AI Task API source: cited web research per hotel.

Key comes from env PARALLEL_API_KEY only. Never hard-code it.
Every price must carry a source URL and the exact stay dates, or it is dropped.
"""
import json
import os
import time

import requests

from .. import config as C
from ..models import HotelResult, Offer, OK, BLOCKED, PARSE_FAILED, DATES_UNCONFIRMED

BASE = "https://api.parallel.ai/v1/tasks/runs"
PROCESSOR = os.environ.get("PARALLEL_PROCESSOR", "core")
STAY = f"{C.CHECK_IN.isoformat()} to {C.CHECK_OUT.isoformat()}"

SCHEMA = {
    "type": "object",
    "properties": {
        "hotel_name_found": {"type": "string"},
        "star_class": {"type": ["number", "null"], "description": "Official hotel star class (not review score). null if not found."},
        "star_source_url": {"type": ["string", "null"]},
        "google_rating": {"type": ["number", "null"]},
        "google_review_count": {"type": ["integer", "null"], "description": "Google Maps/Google Hotels review count only. null if not seen on Google."},
        "walk_minutes_to_dubai_mall": {"type": ["integer", "null"], "description": "Google Maps WALKING time. Not driving, not straight-line."},
        "metro_minutes_to_burj_khalifa_dubai_mall_station": {"type": ["integer", "null"], "description": "Google Maps transit time using Dubai Metro, door to station."},
        "offers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "seller": {"type": "string"},
                    "dates_priced": {"type": "string", "description": "Exact check-in to check-out the page priced, YYYY-MM-DD to YYYY-MM-DD"},
                    "adults": {"type": ["integer", "null"]},
                    "breakfast_included": {"type": "boolean"},
                    "total_price_3_nights": {"type": "number"},
                    "currency": {"type": "string", "description": "ISO code as shown, e.g. CAD, AED, USD"},
                    "taxes_and_fees_included": {"type": ["boolean", "null"]},
                    "refundable": {"type": ["boolean", "null"]},
                    "cancellation_terms": {"type": "string"},
                    "payment_terms": {"type": "string"},
                    "promo": {"type": "string"},
                    "url": {"type": "string"},
                },
                "required": ["seller", "dates_priced", "breakfast_included", "total_price_3_nights", "currency", "url"],
            },
        },
        "unverified_notes": {"type": "string"},
    },
    "required": ["hotel_name_found", "offers"],
}


def _prompt(name: str, hint: str) -> str:
    return (
        f"Hotel: {name} ({hint}). Stay: check-in Saturday {C.CHECK_IN:%B %-d, %Y}, check-out Tuesday "
        f"{C.CHECK_OUT:%B %-d, %Y}, {C.NIGHTS} nights, {C.ADULTS} adults, {C.ROOMS} room, no children. "
        "Find current prices for EXACTLY these dates from: Google Hotels seller list, Booking.com, Expedia, "
        "Agoda, Trip.com, Hotels.com, HotelsCombined, Stayforlong, Clicktrip, MakeMyTrip, and the hotel's "
        "official site. For each seller give the cheapest room-only rate and cheapest breakfast-included rate "
        "separately, as the FULL 3-night total, saying whether taxes/fees are included. Also give the official "
        "star class, the Google rating and Google review count, Google Maps walking minutes to The Dubai Mall, "
        "and Dubai Metro transit minutes to Burj Khalifa/Dubai Mall station. Never estimate or invent: if a "
        "value was not seen on a page, return null and say so in unverified_notes. Do not treat a blocked or "
        "unavailable page as sold out. Every offer needs the URL where the price was seen."
    )


def _post(key: str, body: dict) -> dict:
    r = requests.post(BASE, headers={"x-api-key": key, "Content-Type": "application/json"},
                      json=body, timeout=60)
    r.raise_for_status()
    return r.json()


def _result(key: str, run_id: str, max_wait_s: int = 900) -> dict:
    hdr = {"x-api-key": key}
    deadline = time.time() + max_wait_s
    while time.time() < deadline:
        r = requests.get(f"{BASE}/{run_id}/result", headers=hdr, params={"timeout": 120}, timeout=180)
        if r.status_code == 200:
            return r.json()
        if r.status_code not in (202, 404, 408, 425, 503, 504):
            r.raise_for_status()
        time.sleep(10)
    raise TimeoutError("Parallel run did not finish")


def start(name: str, hint: str) -> str | None:
    key = os.environ.get("PARALLEL_API_KEY")
    if not key:
        return None
    run = _post(key, {
        "input": _prompt(name, hint),
        "processor": PROCESSOR,
        "task_spec": {"output_schema": {"type": "json", "json_schema": SCHEMA}},
    })
    return run.get("run_id") or run.get("id")


def apply(h: HotelResult, run_id: str | None) -> None:
    key = os.environ.get("PARALLEL_API_KEY")
    if not key or not run_id:
        return
    try:
        res = _result(key, run_id)
    except Exception as e:
        h.seller_status["Parallel AI"] = f"{BLOCKED} ({type(e).__name__})"
        return
    out = res.get("output", res)
    content = out.get("content")
    if isinstance(content, str):
        try:
            content = json.loads(content)
        except json.JSONDecodeError:
            content = None
    if not isinstance(content, dict):
        h.seller_status["Parallel AI"] = PARSE_FAILED
        return
    h.seller_status["Parallel AI"] = OK
    merge(h, content, out.get("basis") or [])


def merge(h: HotelResult, c: dict, basis: list) -> None:
    """Fill only missing facts. Drop any offer without exact dates + URL."""
    if h.star_rating is None and c.get("star_class"):
        h.star_rating = float(c["star_class"]); h.star_source = "Parallel AI (cited)"
    if h.google_review_count is None and c.get("google_review_count"):
        h.google_review_count = int(c["google_review_count"])
        h.google_rating = c.get("google_rating")
    if h.walk_min is None and c.get("walk_minutes_to_dubai_mall") is not None:
        h.walk_min = int(c["walk_minutes_to_dubai_mall"]); h.metro_note = "Parallel AI (cited)"
    if h.metro_min is None and c.get("metro_minutes_to_burj_khalifa_dubai_mall_station") is not None:
        h.metro_min = int(c["metro_minutes_to_burj_khalifa_dubai_mall_station"])
    low_conf = {b.get("field") for b in basis if str(b.get("confidence", "")).lower() == "low"}
    if low_conf:
        h.notes.append("Parallel AI low confidence on: " + ", ".join(sorted(filter(None, low_conf))))
    dropped = 0
    for o in c.get("offers") or []:
        dates_ok = o.get("dates_priced", "").replace(" ", "") == STAY.replace(" ", "")
        adults_ok = o.get("adults") in (None, C.ADULTS)
        if not (dates_ok and adults_ok and o.get("url") and o.get("total_price_3_nights")):
            dropped += 1
            continue
        h.offers.append(Offer(
            seller=f"{o['seller']} (via Parallel)",
            room_type="breakfast" if o.get("breakfast_included") else "room_only",
            currency_as_shown=(o.get("currency") or "").upper() or None,
            total_3n_shown=float(o["total_price_3_nights"]),
            taxes_included=o.get("taxes_and_fees_included"),
            refundable=o.get("refundable"),
            cancellation_terms=o.get("cancellation_terms") or "unverified",
            pay_terms=o.get("payment_terms") or "unverified",
            promo=o.get("promo") or "",
            url=o["url"],
            dates_confirmed=True,
        ))
    if dropped:
        h.notes.append(f"Parallel AI: {dropped} offer(s) dropped (dates/occupancy/URL not confirmed).")
    if c.get("unverified_notes"):
        h.notes.append("Parallel AI unverified: " + c["unverified_notes"][:300])
