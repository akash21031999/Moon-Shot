"""Walk and metro times. Google Maps directions only, never straight-line or driving."""
import os
import re
from datetime import datetime
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

import requests

from .. import config as C
from ..prices import parse_minutes
from .browser import goto, looks_blocked, polite_pause

API = "https://maps.googleapis.com/maps/api/directions/json"


def _api(origin: str, dest: str, mode: str) -> tuple[int | None, str]:
    key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not key:
        return None, "no API key"
    dep = int(datetime(2027, 1, 10, 10, 0, tzinfo=ZoneInfo(C.STAY_TZ)).timestamp())
    p = {"origin": origin, "destination": dest, "mode": mode, "key": key}
    if mode == "transit":
        p.update({"transit_mode": "subway|rail", "departure_time": dep})
    try:
        j = requests.get(API, params=p, timeout=20).json()
        leg = j["routes"][0]["legs"][0]
        mins = round(leg["duration"]["value"] / 60)
        note = "Google Directions API"
        if mode == "transit":
            lines = [s["transit_details"]["line"].get("short_name") or s["transit_details"]["line"].get("name", "")
                     for s in leg["steps"] if s.get("travel_mode") == "TRANSIT"]
            vehicles = {s["transit_details"]["line"]["vehicle"]["type"] for s in leg["steps"]
                        if s.get("travel_mode") == "TRANSIT"}
            if not vehicles & {"SUBWAY", "METRO_RAIL", "HEAVY_RAIL", "RAIL"}:
                return None, f"transit route not by metro ({', '.join(vehicles) or 'walk only'})"
            note += f"; lines: {', '.join(lines)}"
        return mins, note
    except Exception as e:
        return None, f"API error: {e}"


def _scrape(page, origin: str, dest: str, mode: str) -> tuple[int | None, str]:
    url = (f"https://www.google.com/maps/dir/?api=1&origin={quote_plus(origin)}"
           f"&destination={quote_plus(dest)}&travelmode={mode}&hl=en")
    status, text = goto(page, url)
    if text.startswith("__error__") or looks_blocked(status, text):
        return None, "blocked, not verified"
    page.wait_for_timeout(4000)
    text = page.inner_text("body")
    m = re.search(r"\n\s*((?:\d+\s*hr\s*)?\d+\s*min)\s*\n", text)
    mins = parse_minutes(m.group(1)) if m else None
    if mins is None:
        return None, "parse failed, not verified"
    note = "Google Maps (scraped)"
    if mode == "transit":
        if not re.search(r"Red Line|Green Line|\bMRed\b|\bMGrn\b|Metro", text):
            return None, "transit route not confirmed as metro"
        note += "; metro route"
    polite_pause(2, 5)
    return mins, note


def times(page, name: str, hint: str) -> tuple[int | None, int | None, str]:
    origin = f"{name}, {hint}"
    walk, wn = _api(origin, C.WALK_DEST, "walking")
    if walk is None:
        walk, wn = _scrape(page, origin, C.WALK_DEST, "walking")
    metro, mn = _api(origin, C.METRO_DEST, "transit")
    if metro is None:
        metro, mn = _scrape(page, origin, C.METRO_DEST, "transit")
    return walk, metro, f"walk: {wn}; metro: {mn}"
