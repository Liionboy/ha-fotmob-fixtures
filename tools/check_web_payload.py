#!/usr/bin/env python3
"""Offline check: extract the team payload from a saved FotMob page.

Usage:
    python3 tools/check_web_payload.py saved_page.html [TEAM_ID]

Prints the fields each sensor reads, so a payload reshape is obvious.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

_NEXT_DATA_RE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL)


def extract(html: str, team_id: str) -> dict:
    match = _NEXT_DATA_RE.search(html)
    if not match:
        raise SystemExit("no __NEXT_DATA__ block found")
    data = json.loads(match.group(1))
    fallback = data["props"]["pageProps"].get("fallback", {}) or {}
    for key, team in fallback.items():
        if isinstance(team, dict) and str(team.get("details", {}).get("id")) == str(team_id):
            return team
    raise SystemExit(f"team {team_id} not present in page payload (keys: {list(fallback)})")


def main() -> None:
    path = pathlib.Path(sys.argv[1])
    team_id = sys.argv[2] if len(sys.argv) > 2 else None
    html = path.read_text(encoding="utf-8", errors="replace")

    if team_id is None:
        match = _NEXT_DATA_RE.search(html)
        data = json.loads(match.group(1))
        key = next(iter(data["props"]["pageProps"]["fallback"]))
        team_id = key.replace("team-", "")

    team = extract(html, team_id)

    details = team.get("details", {})
    overview = team.get("overview", {}) or {}
    fixtures = (team.get("fixtures", {}).get("allFixtures", {}) or {}).get("fixtures", [])
    upcoming = [f for f in fixtures if not f.get("status", {}).get("started")]
    coach = {}
    for group in (team.get("squad", {}) or {}).get("squad", []) or []:
        if isinstance(group, dict) and str(group.get("title", "")).lower() == "coach":
            members = group.get("members") or []
            if members:
                coach = members[0]

    print(f"team_id         : {details.get('id')} ({details.get('name')})")
    print(f"fixtures        : {len(fixtures)} total, {len(upcoming)} upcoming")
    if upcoming:
        nxt = upcoming[0]
        print(f"next match      : {nxt.get('home', {}).get('name')} vs {nxt.get('away', {}).get('name')} "
              f"@ {nxt.get('status', {}).get('utcTime')}")
    print(f"table blocks    : {len(team.get('table', []) or [])}")
    print(f"overview keys   : {sorted(overview.keys())}")
    print(f"topPlayers      : {sorted((overview.get('topPlayers') or {}).keys())}")
    print(f"venue           : {(overview.get('venue') or {}).get('name')}")
    print(f"coach (squad)   : {coach.get('name')}")
    stats = team.get("stats", {}) or {}
    print(f"stats players   : {len(stats.get('players', []) or [])}")
    print(f"transfers       : {len((team.get('transfers') or {}).get('data', []) or [])}")
    print(f"history         : {sorted((team.get('history') or {}).keys())}")


if __name__ == "__main__":
    main()
