"""Config flow for FotMob Fixtures integration."""
from __future__ import annotations

import logging
import re
from typing import Any

import async_timeout
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_TEAM_ID,
    CONF_UPDATE_INTERVAL,
    CONF_USE_WEB_FALLBACK,
    DEFAULT_UPDATE_INTERVAL_MINUTES,
    DEFAULT_USE_WEB_FALLBACK,
    DOMAIN,
    WEB_BASE_URL,
)

_LOGGER = logging.getLogger(__name__)

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_TEAM_ID): str,
        vol.Optional("name"): str,
        vol.Optional(
            CONF_UPDATE_INTERVAL, default=DEFAULT_UPDATE_INTERVAL_MINUTES
        ): vol.All(vol.Coerce(int), vol.Range(min=1, max=1440)),
        vol.Optional(
            CONF_USE_WEB_FALLBACK, default=DEFAULT_USE_WEB_FALLBACK
        ): bool,
    }
)

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(
            CONF_UPDATE_INTERVAL, default=DEFAULT_UPDATE_INTERVAL_MINUTES
        ): vol.All(vol.Coerce(int), vol.Range(min=1, max=1440)),
        vol.Optional(
            CONF_USE_WEB_FALLBACK, default=DEFAULT_USE_WEB_FALLBACK
        ): bool,
    }
)

_NEXT_DATA_RE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL)


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Validate the team ID against the team page.

    The JSON API answers 401 ("x-mas-rejected: missing") but the team page still
    renders for any valid ID, so we check that page instead.
    """
    team_id = str(data[CONF_TEAM_ID]).strip()

    if not team_id.isdigit():
        raise InvalidTeam

    session = async_get_clientsession(hass)
    url = f"{WEB_BASE_URL}/teams/{team_id}/overview"

    try:
        async with async_timeout.timeout(30):
            response = await session.get(url, headers={"User-Agent": _UA})
            if response.status != 200:
                raise InvalidTeam
            html = await response.text()
    except InvalidTeam:
        raise
    except Exception as err:  # noqa: BLE001
        _LOGGER.error("Error validating FotMob team %s: %s", team_id, err)
        raise CannotConnect from err

    match = _NEXT_DATA_RE.search(html)
    if not match:
        raise InvalidTeam

    import json

    try:
        next_data = json.loads(match.group(1))
    except ValueError as err:
        raise InvalidTeam from err

    fallback = (
        next_data.get("props", {}).get("pageProps", {}).get("fallback", {}) or {}
    )
    team_data = fallback.get(f"team-{team_id}") or {}
    details = team_data.get("details") if isinstance(team_data, dict) else {}
    name = (details or {}).get("name")
    if not name:
        raise InvalidTeam

    return {"title": name}


class FotMobFixturesConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for FotMob Fixtures."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        if user_input is None:
            return self.async_show_form(
                step_id="user", data_schema=STEP_USER_DATA_SCHEMA
            )

        errors = {}
        team_id = str(user_input.get(CONF_TEAM_ID, "")).strip()

        try:
            info = await validate_input(self.hass, user_input)
        except CannotConnect:
            errors["base"] = "cannot_connect"
        except InvalidTeam:
            errors[CONF_TEAM_ID] = "invalid_team"
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception("Unexpected exception")
            errors["base"] = "unknown"
        else:
            await self.async_set_unique_id(f"fotmob_fixtures_{team_id}")
            self._abort_if_unique_id_configured()

            title = user_input.get("name") or info["title"]
            data = {CONF_TEAM_ID: team_id, "name": user_input.get("name", "")}
            options = {
                CONF_UPDATE_INTERVAL: user_input.get(
                    CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL_MINUTES
                ),
                CONF_USE_WEB_FALLBACK: user_input.get(
                    CONF_USE_WEB_FALLBACK, DEFAULT_USE_WEB_FALLBACK
                ),
            }
            return self.async_create_entry(title=title, data=data, options=options)

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> "FotMobFixturesOptionsFlow":
        """Return the options flow."""
        return FotMobFixturesOptionsFlow(config_entry)


class FotMobFixturesOptionsFlow(config_entries.OptionsFlow):
    """Options for an existing FotMob Fixtures entry."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialise options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        options = self.config_entry.options or {}
        schema = self.add_suggested_values_to_schema(
            OPTIONS_SCHEMA,
            {
                CONF_UPDATE_INTERVAL: options.get(
                    CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL_MINUTES
                ),
                CONF_USE_WEB_FALLBACK: options.get(
                    CONF_USE_WEB_FALLBACK, DEFAULT_USE_WEB_FALLBACK
                ),
            },
        )
        return self.async_show_form(step_id="init", data_schema=schema)


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidTeam(HomeAssistantError):
    """Error to indicate there is invalid team ID."""
