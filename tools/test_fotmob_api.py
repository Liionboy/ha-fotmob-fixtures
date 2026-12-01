#!/usr/bin/env python3
"""Quick diagnostic for FotMob API endpoints.

Usage:
    python3 tools/test_fotmob_api.py [TEAM_ID]

Reports the HTTP status of every endpoint the integration uses.
Exit code 0 if the primary team endpoint answers 200, 1 otherwise.
"""
from __future__ import annotations

import sys
import urllib.error
import urllib.request

TEAM_ID = sys.argv[1] if len(sys.argv) > 1 else "9738"

BASE = f"https://www.fotmob.com/api/data/teams?id={TEAM_ID}"
ENDPOINTS = {
    "teams (overview)": BASE,
    "teams&tab=transfers": f"{BASE}&tab=transfers",
    "teams&tab=history": f"{BASE}&tab=history",
    "teams&tab=squad": f"{BASE}&tab=squad",
    "teams&tab=stats": f"{BASE}&tab=stats",
    "leagues": "https://www.fotmob.com/api/data/leagues?id=189",
    "search/suggest": "https://www.fotmob.com/api/data/search/suggest?term=steaua",
}

HEADERS = {
    # Same UA the integration sends; identify it so nobody wonders whose traffic this is.
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


def probe(url: str) -> tuple[int | None, str]:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read(400)
            return resp.status, body[:160].decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        rejected = err.headers.get("x-mas-rejected") if err.headers else None
        return err.code, f"x-mas-rejected: {rejected}"
    except Exception as err:  # noqa: BLE001 - diagnostic only
        return None, repr(err)


def main() -> int:
    ok_primary = False
    for name, url in ENDPOINTS.items():
        status, detail = probe(url)
        print(f"{name:24s} HTTP {status}  {detail}")
        if name.startswith("teams (overview)") and status == 200:
            ok_primary = True
    return 0 if ok_primary else 1


if __name__ == "__main__":
    raise SystemExit(main())
