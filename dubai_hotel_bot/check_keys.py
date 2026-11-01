"""Report which API keys are connected. Prints status only, never key values."""
import os
import sys

import requests

from .scrapers import serpapi


def main() -> int:
    ok = True
    for name in ("SERPAPI_KEY", "PARALLEL_API_KEY", "GOOGLE_MAPS_API_KEY"):
        print(f"{name}: {'set' if os.environ.get(name) else 'MISSING'}")
    if serpapi.key():
        try:
            a = serpapi.account()
            print(f"SerpApi: connected · plan={a.get('plan_name')} · "
                  f"searches_left={a.get('total_searches_left', a.get('plan_searches_left'))}")
        except Exception as e:
            ok = False
            print(f"SerpApi: key set but check failed ({type(e).__name__})")
    if os.environ.get("PARALLEL_API_KEY"):
        try:
            r = requests.get("https://api.parallel.ai/v1/tasks/runs/healthcheck",
                             headers={"x-api-key": os.environ["PARALLEL_API_KEY"]}, timeout=20)
            print(f"Parallel AI: reachable (HTTP {r.status_code}; 401 = bad key)")
            ok &= r.status_code != 401
        except Exception as e:
            ok = False
            print(f"Parallel AI: unreachable ({type(e).__name__})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
