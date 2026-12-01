"""Constants for the FotMob Fixtures integration."""

DOMAIN = "fotmob_fixtures"
CONF_TEAM_ID = "team_id"
CONF_UPDATE_INTERVAL = "update_interval"
CONF_USE_WEB_FALLBACK = "use_web_fallback"

DEFAULT_UPDATE_INTERVAL_MINUTES = 5
DEFAULT_USE_WEB_FALLBACK = True

# FotMob's JSON API (/api/data/*) now requires a signed "x-mas" header that is
# produced by obfuscated client code. Without it every call answers
# HTTP 401 + "x-mas-rejected: missing". The team page HTML still embeds the very
# same payload inside <script id="__NEXT_DATA__">, so we read it from there.
WEB_BASE_URL = "https://www.fotmob.com"
NEXT_DATA_MARKER = 'id="__NEXT_DATA__"'
