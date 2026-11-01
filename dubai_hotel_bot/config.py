"""Fixed trip parameters and watchlist. Do not change trip values without the user's say-so."""
from datetime import date
from pathlib import Path

# ---- Trip (fixed) ----
DESTINATION = "Downtown Dubai / Business Bay, Dubai, UAE"
CHECK_IN = date(2027, 1, 9)    # Saturday
CHECK_OUT = date(2027, 1, 12)  # Tuesday
NIGHTS = (CHECK_OUT - CHECK_IN).days  # 3
ADULTS = 2
ROOMS = 1
CHILDREN = 0

assert CHECK_IN.weekday() == 5, "Jan 9 2027 must be a Saturday"
assert NIGHTS == 3

# ---- Filter ----
MIN_STARS = 3.0
MIN_GOOGLE_REVIEWS = 1000
MAX_WALK_MIN = 15
MAX_METRO_MIN = 25
ALERT_NIGHTLY_CAD = 100.0
DROP_ALERT_PCT = 0.05
BREAKFAST_OK_PREMIUM_CAD = 20.0  # per night

# ---- Timezones ----
STAY_TZ = "Asia/Dubai"
REPORT_TZ = "America/Toronto"

# ---- Landmarks ----
WALK_DEST = "The Dubai Mall, Downtown Dubai"
METRO_DEST = "Burj Khalifa/Dubai Mall Metro Station, Dubai"

# ---- Paths ----
BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
LOG_FILE = DATA / "price_log.jsonl"      # one JSON record per hotel per run
STATE_FILE = DATA / "state.json"         # alert dedupe + cached locations
ALERT_FILE = DATA / "latest_alert.md"    # written only when an alert fires
REPORT_FILE = DATA / "latest_report.md"  # full table every run (silent, not an alert)

# ---- Sellers to check ----
SELLERS = [
    "Booking.com", "Expedia", "Agoda", "Trip.com", "Hotels.com",
    "HotelsCombined", "Stayforlong", "Clicktrip", "MakeMyTrip", "Official site",
]

# ---- Watchlist ----
# Star class here is the user's prior shortlist. Bot re-verifies it on Google each run.
# address_hint helps Google/Maps find the right property.
WATCHLIST = [
    {"name": "Rove Downtown Dubai", "stars": 3, "address_hint": "312 Al Mustaqbal St, Zabeel 2, Dubai"},
    {"name": "Rove City Walk", "stars": 3, "address_hint": "City Walk, Al Wasl, Dubai"},
    {"name": "Millennium Plaza Downtown Dubai", "stars": 5, "address_hint": "Sheikh Zayed Rd, Dubai"},
    {"name": "Four Points by Sheraton Sheikh Zayed Road", "stars": 4, "address_hint": "Sheikh Zayed Rd, Dubai"},
    {"name": "Gevora Hotel", "stars": 4, "address_hint": "Sheikh Zayed Rd, Dubai"},
    {"name": "LEVA Hotel Mazaya Centre", "stars": 4, "address_hint": "Mazaya Centre, Sheikh Zayed Rd, Dubai"},
    {"name": "Park Regis Business Bay", "stars": 4, "address_hint": "Business Bay, Dubai"},
    {"name": "Grand Mercure Dubai Business Bay", "stars": 4, "address_hint": "Business Bay, Dubai"},
    {"name": "Radisson Blu Hotel Dubai Waterfront", "stars": 5, "address_hint": "Business Bay, Dubai"},
    {"name": "Swissotel Al Murooj Dubai", "stars": None, "address_hint": "Al Murooj Complex, Downtown Dubai"},
    {"name": "Vida Downtown", "stars": 4, "address_hint": "Downtown Dubai"},
    {"name": "Manzil Downtown", "stars": 4, "address_hint": "Downtown Dubai"},
    {"name": "Wyndham Downtown Dubai", "stars": None, "address_hint": "Boulevard St, Downtown Dubai",
     "aliases": ["Ramada by Wyndham Downtown Dubai", "Ramada Downtown Dubai"]},
]

# Benchmarks only. Never qualify. Shown in the excluded list.
BENCHMARKS = [
    {"name": "Holiday Inn Express Dubai Airport", "address_hint": "Al Garhoud, Dubai"},
    {"name": "Holiday Inn Express Dubai Jumeirah", "address_hint": "Al Satwa, Dubai"},
]

# Discovery: extra searches to find new hotels near Downtown / Business Bay.
DISCOVERY_QUERIES = ["Downtown Dubai", "Business Bay, Dubai"]
DISCOVERY_MAX_NEW = 12

# Polite scraping
MIN_DELAY_S = 4.0
MAX_DELAY_S = 9.0
