from dataclasses import dataclass, field, asdict

OK = "ok"
BLOCKED = "blocked, not verified"
NOT_FOUND = "not found on site"
PARSE_FAILED = "parse failed, not verified"
DATES_UNCONFIRMED = "dates not confirmed, price discarded"


@dataclass
class Offer:
    seller: str
    room_type: str                      # "room_only" | "breakfast"
    currency_as_shown: str | None
    total_3n_shown: float | None        # full stay, as shown
    taxes_included: bool | None         # None = site did not say
    total_3n_cad: float | None = None
    nightly_cad: float | None = None
    refundable: bool | None = None      # None = unknown. Never assume True.
    cancellation_terms: str = "unverified"
    pay_terms: str = "unverified"
    promo: str = ""
    url: str = ""
    dates_confirmed: bool = False


@dataclass
class HotelResult:
    name: str
    is_benchmark: bool = False
    is_discovered: bool = False
    star_rating: float | None = None
    star_source: str = "unverified"
    google_rating: float | None = None
    google_review_count: int | None = None
    walk_min: int | None = None
    metro_min: int | None = None
    metro_note: str = "unverified"
    offers: list[Offer] = field(default_factory=list)
    seller_status: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def to_dict(self):
        return asdict(self)
