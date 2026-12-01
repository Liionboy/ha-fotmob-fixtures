"""Offline check of the sensor layer against a real FotMob page payload.

Runs the sensor classes with a fake coordinator, so the values the entities would
show are printed without a Home Assistant instance.

Usage:
    python3 tools/simulate_sensors.py saved_page.html [TEAM_ID]
"""
from __future__ import annotations

import asyncio
import importlib
import pathlib
import re
import sys
import types

PAGE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/page2.html")
HTML = PAGE.read_text(encoding="utf-8", errors="replace")

# --- stubs -----------------------------------------------------------------
aiohttp = types.ModuleType("aiohttp")


class _ClientError(Exception):
    pass


aiohttp.ClientError = _ClientError
sys.modules.setdefault("aiohttp", aiohttp)

if "async_timeout" not in sys.modules:
    at = types.ModuleType("async_timeout")

    def timeout(_seconds):
        class _Ctx:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *exc):
                return False

        return _Ctx()

    at.timeout = timeout
    sys.modules["async_timeout"] = at

ha = types.ModuleType("homeassistant")
ha.__path__ = []

util = types.ModuleType("homeassistant.util")
util_dt = types.ModuleType("homeassistant.util.dt")


def _now():
    import datetime as _d

    return _d.datetime.now().astimezone()


util_dt.now = _now
util_dt.as_local = lambda value: value
util.dt = util_dt

components = types.ModuleType("homeassistant.components")
components.__path__ = []
comp_sensor = types.ModuleType("homeassistant.components.sensor")


class SensorEntity:
    pass


comp_sensor.SensorEntity = SensorEntity

core = types.ModuleType("homeassistant.core")
core.HomeAssistant = object

config_entries = types.ModuleType("homeassistant.config_entries")
config_entries.ConfigEntry = object

const = types.ModuleType("homeassistant.const")
const.Platform = types.SimpleNamespace(SENSOR="sensor")

helpers = types.ModuleType("homeassistant.helpers")
helpers.__path__ = []
aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
aiohttp_client.async_get_clientsession = lambda hass: hass
entity_platform = types.ModuleType("homeassistant.helpers.entity_platform")
entity_platform.AddEntitiesCallback = object
update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")


class _Coordinator:
    def __init__(self, hass, logger, name=None, update_interval=None):
        self.hass = hass
        self.data = None


class _UpdateFailed(Exception):
    pass


class CoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator


update_coordinator.DataUpdateCoordinator = _Coordinator
update_coordinator.UpdateFailed = _UpdateFailed
update_coordinator.CoordinatorEntity = CoordinatorEntity
helpers.aiohttp_client = aiohttp_client
helpers.entity_platform = entity_platform
helpers.update_coordinator = update_coordinator
ha.helpers = helpers
ha.util = util

sys.modules.update(
    {
        "homeassistant": ha,
        "homeassistant.util": util,
        "homeassistant.util.dt": util_dt,
        "homeassistant.components": components,
        "homeassistant.components.sensor": comp_sensor,
        "homeassistant.config_entries": config_entries,
        "homeassistant.const": const,
        "homeassistant.core": core,
        "homeassistant.helpers": helpers,
        "homeassistant.helpers.aiohttp_client": aiohttp_client,
        "homeassistant.helpers.entity_platform": entity_platform,
        "homeassistant.helpers.update_coordinator": update_coordinator,
    }
)

sys.path.insert(0, "custom_components")
coordinator_mod = importlib.import_module("fotmob_fixtures.coordinator")
sensor_mod = importlib.import_module("fotmob_fixtures.sensor")

TEAM_ID = sys.argv[2] if len(sys.argv) > 2 else "9738"


class FakeSession:
    async def get(self, url, headers=None):
        status = 401 if "/api/data/" in url else 200
        path = "/teams/9738/overview/rapid-bucuresti" if status == 200 else ""

        class Resp:
            def __init__(self):
                self.status = status
                self.url = types.SimpleNamespace(path=path)

            async def text(self):
                return HTML

            async def json(self):
                return {}

        return Resp()


async def main() -> None:
    coord = coordinator_mod.FotMobDataUpdateCoordinator(FakeSession(), TEAM_ID, {})
    coord.data = await coord._async_update_data()

    classes = [
        sensor_mod.FotMobMatchSensor,
        sensor_mod.FotMobLeaguePositionSensor,
        sensor_mod.FotMobLeaguePointsSensor,
        sensor_mod.FotMobTeamFormSensor,
        sensor_mod.FotMobMatchesPlayedSensor,
        sensor_mod.FotMobTopScorerSensor,
        sensor_mod.FotMobTopAssistSensor,
        sensor_mod.FotMobTopRatingSensor,
        sensor_mod.FotMobTeamTransfersSensor,
        sensor_mod.FotMobTeamHistorySensor,
        sensor_mod.FotMobLeagueTableSensor,
        sensor_mod.FotMobStadiumSensor,
        sensor_mod.FotMobCoachSensor,
    ]

    bad = 0
    for cls in classes:
        try:
            entity = cls(coord, TEAM_ID)
            state = entity.state
            attrs = getattr(entity, "extra_state_attributes", None) or {}
            keys = list(attrs)[:6] if isinstance(attrs, dict) else []
            flag = ""
            if state in (None, "", "N/A", "Unknown", "unavailable"):
                flag = "  <-- check"
                bad += 1
            print(f"{cls.__name__:32s} = {state!r}  attrs={keys}{flag}")
        except Exception as err:  # noqa: BLE001
            bad += 1
            print(f"{cls.__name__:32s} FAILED: {type(err).__name__}: {err}")

    print(f"\n{bad} sensor(s) without a value")


asyncio.run(main())
