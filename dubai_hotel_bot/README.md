# Dubai hotel price bot

Price check only. Never books, pays, signs in, or enters card details.

**Stay:** Sat Jan 9 → Tue Jan 12, 2027 · 3 nights · 2 adults · 1 room.
**Filter:** ≥3★ class · ≥1,000 Google reviews · walk ≤15 min **or** metro ≤25 min to Burj Khalifa / Dubai Mall.
**Alert:** under $100 CAD/night, new qualifier, or ≥5% drop from last alert.

## How it runs
- GitHub Actions, daily at 6:17 am Toronto (`.github/workflows/dubai-hotel-bot.yml`).
- Key check only: Run workflow → tick `check_only`. Summary shows set/MISSING + SerpApi searches left.
- Manual run: Actions tab → "Dubai hotel price check" → Run workflow.
- Alert = a new GitHub issue (GitHub emails you). No alert = silent.
- Every run appends to `data/price_log.jsonl` and rewrites `data/latest_report.md`.

## Sources
| Data | Source |
|---|---|
| Star class, Google rating, review count | Google Hotels |
| Seller prices (Booking, Expedia, Agoda, Trip.com, Hotels.com, official site, …) | Google Hotels seller list |
| Room-only vs breakfast, cancellation, taxes | Booking.com room table |
| Walk / metro minutes | Google Directions API (`GOOGLE_MAPS_API_KEY` secret), else Google Maps page |
| Expedia, Agoda, Trip.com, Hotels.com, HotelsCombined, Stayforlong, Clicktrip, MakeMyTrip direct | Reachability probe only; price comes from Google Hotels when listed |
| Cited web research: prices, stars, reviews, walk/metro (fills gaps) | Parallel AI Task API (`PARALLEL_API_KEY` secret) |
| CAD rates | open.er-api.com |

## Honesty rules in code
- Blocked page → `blocked, not verified`. Never "sold out".
- Dates not confirmed as Sat Jan 9 → Tue Jan 12 → price discarded.
- Missing star / reviews / walk time → `unverified`, hotel cannot qualify.
- Unknown refundability stays `unverified`, never assumed refundable.
- Totals without stated taxes are flagged `⚠taxes?`.

## Secrets (Settings → Secrets and variables → Actions)
- `SERPAPI_KEY` — SerpApi Google Hotels. Main price source. Budget 7 searches/run (~210/month, free plan 250).
- `PARALLEL_API_KEY` — Parallel AI. Offers kept only with exact dates + source URL.
- `PARALLEL_PROCESSOR` (env, optional) — default `core`.

## Optional: Google Maps API key
Settings → Secrets and variables → Actions → New secret `GOOGLE_MAPS_API_KEY`.
Enable "Directions API". Gives reliable walk + metro-only times.

## Local
```
pip install -r requirements-hotel-bot.txt && python -m playwright install chromium
python -m dubai_hotel_bot.run --limit 3
python -m pytest -q tests/test_hotel_bot.py
```
