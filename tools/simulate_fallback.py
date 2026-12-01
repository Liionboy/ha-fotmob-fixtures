"""Simulate the coordinator web fallback with a real page and a fake session."""
import asyncio
import sys
import types

# --- stub third-party modules not installed on this host -------------------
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

# --- stub the Home Assistant modules the coordinator imports ---------------
ha = types.ModuleType("homeassistant")
ha.__path__ = []  # mark it as a package so submodules can load
helpers = types.ModuleType("homeassistant.helpers")
aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")


class _Coordinator:
    def __init__(self, hass, logger, name=None, update_interval=None):
        self.hass = hass
        self.name = name
        self.data = None


class _UpdateFailed(Exception):
    pass


aiohttp_client.async_get_clientsession = lambda hass: hass
update_coordinator.DataUpdateCoordinator = _Coordinator
update_coordinator.UpdateFailed = _UpdateFailed
helpers.aiohttp_client = aiohttp_client
helpers.update_coordinator = update_coordinator
ha.helpers = helpers
ce = types.ModuleType("homeassistant.config_entries")
ce.ConfigEntry = object
const = types.ModuleType("homeassistant.const")
const.Platform = types.SimpleNamespace(SENSOR="sensor")
core = types.ModuleType("homeassistant.core")
core.HomeAssistant = object
sys.modules.update(
    {
        "homeassistant.core": core,
        "homeassistant.config_entries": ce,
        "homeassistant.const": const,
        "homeassistant": ha,
        "homeassistant.helpers": helpers,
        "homeassistant.helpers.aiohttp_client": aiohttp_client,
        "homeassistant.helpers.update_coordinator": update_coordinator,
    }
)

sys.path.insert(0, "custom_components")
import importlib  # noqa: E402

co = importlib.import_module("fotmob_fixtures.coordinator")

HTML = open("/tmp/page2.html", encoding="utf-8", errors="replace").read()


class FakeResponse:
    def __init__(self, status, text="", url=""):
        self.status = status
        self._text = text
        self.url = types.SimpleNamespace(path=url)

    async def text(self):
        return self._text

    async def json(self):
        return {}


class FakeSession:
    """API always answers 401; the team page answers with saved HTML."""

    def __init__(self):
        self.calls = []

    async def get(self, url, headers=None):
        self.calls.append(url)
        if "/api/data/" in url:
            return FakeResponse(401)
        if "/teams/9738/overview" in url:
            return FakeResponse(200, HTML, "/teams/9738/overview/rapid-bucuresti")
        return FakeResponse(404)

    async def __await__(self):  # not used
        raise RuntimeError


async def main():
    session = FakeSession()
    coord = co.FotMobDataUpdateCoordinator(session, "9738", {})
    data = await coord._async_update_data()

    details = data.get("details", {})
    fixtures = data.get("fixtures", {}).get("allFixtures", {}).get("fixtures", [])
    upcoming = [f for f in fixtures if not f.get("status", {}).get("started")]
    print("source        :", coord.last_source)
    print("slug cached   :", coord.web_slug)
    print("team          :", details.get("id"), details.get("name"))
    print("fixtures      :", len(fixtures), "upcoming:", len(upcoming))
    print("table blocks  :", len(data.get("table") or []))
    print("topPlayers    :", sorted((data.get("overview", {}).get("topPlayers") or {}).keys()))
    print("stats players :", len((data.get("stats") or {}).get("players", [])))
    print("calls         :", coord and session.calls)
    assert coord.last_source == "web"
    assert details.get("name") == "Rapid București"
    assert upcoming, "no upcoming fixtures parsed"
    assert coord.web_slug == "rapid-bucuresti"

    # second poll should hit the cached slug directly
    await coord._async_update_data()
    print("2nd call      :", session.calls[-1])
    assert session.calls[-1].endswith("/teams/9738/overview/rapid-bucuresti")
    print("OK")


asyncio.run(main())
