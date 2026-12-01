"""Data update coordinator for the FotMob Fixtures integration.

FotMob's public JSON API (``/api/data/*``) started answering ``HTTP 401`` with
``x-mas-rejected: missing`` once they added the signed ``x-mas`` header. The very
same payload is still embedded in the team page HTML, inside
``<script id="__NEXT_DATA__">`` under ``props.pageProps.fallback["team-<id>"]``.
So the coordinator tries the API first and falls back to the page payload.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import timedelta
from typing import Any

import aiohttp
import async_timeout

from .const import (
    CONF_UPDATE_INTERVAL,
    CONF_USE_WEB_FALLBACK,
    DEFAULT_UPDATE_INTERVAL_MINUTES,
    DEFAULT_USE_WEB_FALLBACK,
    NEXT_DATA_MARKER,
    WEB_BASE_URL,
)

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

_LOGGER = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_DELAY = 5  # seconds between retries
REQUEST_TIMEOUT = 30  # seconds per request

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
}

WEB_HEADERS = {
    **HEADERS,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL
)


class FotMobDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching FotMob data."""

    def __init__(self, hass, team_id, options: dict[str, Any] | None = None):
        """Initialize the coordinator."""
        self.team_id = team_id
        options = options or {}
        self.allow_web_fallback = options.get(
            CONF_USE_WEB_FALLBACK, DEFAULT_USE_WEB_FALLBACK
        )
        interval = options.get(
            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL_MINUTES
        )
        self.last_source: str | None = None
        self._web_slug: str | None = None

        super().__init__(
            hass,
            _LOGGER,
            name=f"FotMob Team {team_id}",
            update_interval=timedelta(minutes=interval),
        )

    @property
    def web_slug(self) -> str:
        """Return the cached team page slug (learned after a successful fetch)."""
        return self._web_slug

    def remember_web_slug(self, slug: str) -> None:
        """Cache the slug so later page fetches skip the redirect."""
        if slug and slug != self._web_slug:
            self._web_slug = slug

    async def _async_update_data(self):
        """Fetch data from FotMob API, falling back to the team page HTML."""
        session = async_get_clientsession(self.hass)
        base_url = f"https://www.fotmob.com/api/data/teams?id={self.team_id}"

        async def fetch_json(url, headers=HEADERS, retries=MAX_RETRIES):
            """Fetch JSON with exponential retry on timeout/network errors."""
            for attempt in range(1, retries + 1):
                try:
                    async with async_timeout.timeout(REQUEST_TIMEOUT):
                        response = await session.get(url, headers=headers)
                        if response.status == 429:
                            wait = RETRY_DELAY * attempt * 2
                            _LOGGER.warning(
                                "Rate limited on %s, waiting %ds (attempt %d/%d)",
                                url,
                                wait,
                                attempt,
                                retries,
                            )
                            await asyncio_sleep(wait)
                            continue
                        if response.status != 200:
                            _LOGGER.debug(
                                "FotMob URL %s answered HTTP %s", url, response.status
                            )
                            return {}, response.status
                        return await response.json(), 200
                except (asyncio.TimeoutError, aiohttp.ClientError) as err:
                    wait = RETRY_DELAY * attempt
                    if attempt < retries:
                        _LOGGER.debug(
                            "Fetch attempt %d/%d failed for %s: %s. Retrying in %ds...",
                            attempt,
                            retries,
                            url,
                            err,
                            wait,
                        )
                        await asyncio_sleep(wait)
                    else:
                        _LOGGER.error(
                            "All %d attempts failed for %s: %s", retries, url, err
                        )
                        return {}, None
                except Exception as err:  # noqa: BLE001 - coordinator must not crash
                    _LOGGER.error("Unexpected error fetching FotMob URL %s: %s", url, err)
                    return {}, None
            return {}, None

        try:
            # 1. Fetch overview first
            overview, status = await fetch_json(base_url)
            if status in (401, 403):
                if self.allow_web_fallback:
                    _LOGGER.debug(
                        "FotMob API rejected the request (HTTP %s), using team page fallback",
                        status,
                    )
                    web_data = await self._async_fetch_web_payload(session)
                    if web_data is _WEB_FAILED:
                        raise UpdateFailed(
                            "FotMob refused the request and the team page "
                            "fallback could not be read either"
                        )
                    if web_data:
                        self.last_source = "web"
                        return web_data
                raise UpdateFailed(
                    f"FotMob API refused the request (HTTP {status}). "
                    "Enable the team page fallback in the integration options."
                )
            if not overview:
                raise UpdateFailed("Failed to fetch primary team data from FotMob")

            self.last_source = "api"

            # 2. Discover leagueId for full table data
            league_id = None
            tables = overview.get("table", [])
            if tables:
                league_id = tables[0].get("data", {}).get("leagueId")

            # 3. Fetch secondary data in parallel
            tasks = [
                fetch_json(f"{base_url}&tab=transfers"),
                fetch_json(f"{base_url}&tab=history"),
                fetch_json(f"{base_url}&tab=squad"),
                fetch_json(f"{base_url}&tab=stats"),
            ]

            if league_id:
                # Legacy /api/leagues returns 404; use /api/data/leagues
                tasks.append(
                    fetch_json(f"https://www.fotmob.com/api/data/leagues?id={league_id}")
                )
            else:
                tasks.append(_empty())

            results = await gather_results(tasks)
            transfers = results[0][0]
            history = results[1][0]
            squad = results[2][0]
            stats = results[3][0]
            league_data = results[4][0]

            return _merge_payload(overview, transfers, history, squad, stats, league_data)

        except UpdateFailed:
            raise
        except Exception as err:
            raise UpdateFailed(f"Unexpected error updating FotMob data: {err}") from err

    async def _async_fetch_web_payload(self, session) -> dict | None:
        """Read the team payload embedded in the team page HTML."""
        urls = []
        if self._web_slug:
            urls.append(f"{WEB_BASE_URL}/teams/{self.team_id}/overview/{self._web_slug}")
        urls.append(f"{WEB_BASE_URL}/teams/{self.team_id}/overview")

        for url in urls:
            try:
                async with async_timeout.timeout(REQUEST_TIMEOUT):
                    response = await session.get(url, headers=WEB_HEADERS)
                    if response.status != 200:
                        _LOGGER.debug("Team page %s answered HTTP %s", url, response.status)
                        continue
                    html = await response.text()
                    final_path = str(response.url.path)
            except (asyncio.TimeoutError, aiohttp.ClientError) as err:
                _LOGGER.debug("Failed to fetch team page %s: %s", url, err)
                continue

            payload = _extract_team_payload(html, self.team_id)
            if payload:
                # /teams/<id>/overview/<slug> -> remember the slug
                parts = [p for p in final_path.split("/") if p]
                if len(parts) >= 4 and parts[0] == "teams" and parts[2] == "overview":
                    self.remember_web_slug(parts[3])
                return payload

        _LOGGER.error("Could not extract FotMob data for team %s from the team page", self.team_id)
        return _WEB_FAILED


# --- helpers ---------------------------------------------------------------


_WEB_FAILED = object()


async def _empty():
    """Awaitable placeholder used when a secondary URL is not needed."""
    return {}, None


async def asyncio_sleep(seconds: float) -> None:
    """Sleep helper kept separate so tests can patch it."""
    await asyncio.sleep(seconds)


async def gather_results(tasks):
    """Gather coordinator fetch tasks."""
    return await asyncio.gather(*tasks)


def _merge_payload(overview, transfers, history, squad, stats, league_data) -> dict:
    """Merge the team payload with its secondary tabs."""
    data = dict(overview)
    if transfers:
        data["transfers"] = transfers.get("transfers", {})
    if history:
        data["history"] = history.get("history", {})
    if squad:
        data["squad"] = squad.get("squad", {})
    if stats:
        data["stats_detail"] = stats.get("stats", {})
    if league_data:
        data["league_table"] = league_data
    return data


def _extract_team_payload(html: str, team_id: str) -> dict | None:
    """Extract the team payload from the Next.js page HTML."""
    match = _NEXT_DATA_RE.search(html)
    if not match:
        _LOGGER.debug("No %s block found in FotMob page", NEXT_DATA_MARKER)
        return None

    try:
        next_data = json.loads(match.group(1))
    except (ValueError, TypeError) as err:
        _LOGGER.debug("Invalid __NEXT_DATA__ payload: %s", err)
        return None

    fallback = (
        next_data.get("props", {}).get("pageProps", {}).get("fallback", {})
        or {}
    )
    for key, team_data in fallback.items():
        if not isinstance(key, str) or not key.startswith("team-"):
            continue
        if not isinstance(team_data, dict):
            continue
        if str(team_data.get("details", {}).get("id")) == str(team_id):
            return team_data
        if key == f"team-{team_id}":
            return team_data

    return None
