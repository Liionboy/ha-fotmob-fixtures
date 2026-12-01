# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.10.0] - 2026-12-01

### Fixed

- **HTTP 401 from the FotMob API**: since late November 2026 every `/api/data/*` call answers `401` with `x-mas-rejected: missing`, because FotMob added a signed `x-mas` header that only their obfuscated client code can produce. The integration now falls back to the team page HTML, where the identical payload is embedded in `<script id="__NEXT_DATA__">` under `props.pageProps.fallback["team-<id>"]`. The team slug is learned from the page redirect and cached, so later polls skip it.
- **Config flow validation**: no longer blocked by the 401 API — a new team is validated against its team page and its name is read from the embedded payload.

### Added

- **Options flow**: update interval (1–1440 minutes, default 5) and a switch for the team page fallback (`use_web_fallback`, default on).
- **Duplicate protection**: a team can only be configured once (unique ID).
- `tools/test_fotmob_api.py` and `tools/check_web_payload.py` diagnostics.

## [1.9.5] - 2026-07-06

### Fixed

- **Generic Source Alignment**: Sensors now prefer the modern FotMob payload structure generically across teams: squad data for coach, venue data for stadium, and stats-tab data as a fallback for top scorer, top assist, and top rating.
- **Stats Tab Merge**: The coordinator now fetches and merges `tab=stats`, improving top-player sensor reliability when `overview.topPlayers` is missing or incomplete.
- **Payload Robustness**: Transfers and history sensors now defensively handle partial or missing dict payloads without relying on legacy shapes.

## [1.9.4] - 2026-07-06

### Fixed

- **Coach Source Priority**: The coach sensor now prefers FotMob's `tab=squad` coach entry, matching the official squad page for teams like Rapid Bucuresti where the overview payload reports a different coach.
- **Squad Data Fetch**: The coordinator now fetches and merges the `tab=squad` payload so coach details remain available without relying on stale overview metadata.

## [1.9.3] - 2026-07-06

### Fixed

- **League Table Sensor Crash**: Guarded against FotMob returning `null` for `teamForm` and `nextOpponent`, preventing `AttributeError: 'NoneType' object has no attribute 'items'` during coordinator updates.
- **Composite League Robustness**: Reused the same null-safe handling for opponent-form lookup and form attributes so partial table payloads no longer break entity state updates.

## [1.9.2] - 2026-04-11

### Fixed

- **Config Flow Validation**: Replaced deprecated `https://www.fotmob.com/api/teams?id=...` with `https://www.fotmob.com/api/data/teams?id=...` to prevent team validation failures.
- **League Table Fetch**: Replaced deprecated `https://www.fotmob.com/api/leagues?id=...` with `https://www.fotmob.com/api/data/leagues?id=...` to restore full league table enrichment.
- **Input Robustness**: Added validation guard for unexpected/non-dict API payloads during config validation.

## [1.9.1] - 2026-03-22

### Fixed

- **Timeout Fix**: Increased request timeout from 15s to 30s and added retry logic (3 attempts with exponential backoff) to handle intermittent network issues from Home Assistant instances.
- **Rate Limit Handling**: Added HTTP 429 detection with automatic backoff to prevent being blocked by FotMob.
- **Reduced Polling Frequency**: Changed update interval from 1 minute to 5 minutes to reduce API load and avoid rate limiting.
- **Updated User-Agent**: Modernized Chrome User-Agent string to avoid potential blocking.

## [1.9.0] - 2026-03-21

### Added

- **Async Refactor**: Transitioned from `requests` to `aiohttp` using Home Assistant's `async_get_clientsession`. This prevents blocking the main event loop and improves overall system performance.
- **Dynamic Timezone Handling**: Replaced hardcoded GMT+2 offsets with `dt_util.as_local()`. Match and fixture times now automatically adapt to the user's Home Assistant timezone settings and seasonal changes (Daylight Saving Time).
- **Robust Error Handling**: Implemented comprehensive `try/except` blocks with detailed logging for API requests. Network errors and timeouts are now properly reported in the logs instead of causing silent failures.

### Changed

- Removed `requests` dependency from `manifest.json`.

## [1.8.9] - 2026-03-21

### Fixed

- **Critical API Fix**: Switched to the modern `/api/data/teams` endpoint to resolve the 404 errors caused by FotMob decommissioning the legacy endpoint.
- **Support for Divided League Structures**: Significantly improved the handling of scissioned leagues (Play-off/Play-out) like the Romanian Superliga. The integration now correctly identifies Championship/Relegation groups and prioritizes them in the dashboard view.
- **Data Robustness**: Improved parsing for top players and coach information to ensure sensors remain populated across all team types.

## [1.8.8] - 2026-03-13

### Fixed

- **Form Sensor Template Error**: Fixed an issue where `sensor._form` would return an empty `form_list` attribute for teams in composite leagues, resolving the Jinja `TypeError: 'NoneType' object is not iterable` error in dashboard cards.


## [1.8.7] - 2026-03-13

### Fixed

- **Match Sensor**: Fixed an issue where the opponent's `Rank`, `Form`, and `Difficulty` displayed as `N/A` for teams located in composite sub-leagues (e.g., Play-off/Play-out groups). The sensor now recursively searches all sub-league tables to correctly identify the opponent and extract their stats.


## [1.8.6] - 2026-03-13

### Added

- **Support for Divided League Structures**: Implemented `_find_team_in_tables` helper to support leagues with Play-off/Play-out categories (e.g., Romanian Liga I).
- **Composite Table Handling**: Sensors now correctly identify and prioritize the specific sub-league table where the tracked team is located.

## [1.8.4] - 2026-02-21

### Fixed

- **Coach Sensor**: Corrected the fallback parsing path for coach attributes (`age`, `country`). Detailed info is occasionally located under `overview.lastLineupStats.coach` rather than `overview.coach`.

## [1.8.3] - 2026-02-21

### Fixed

- **Coach Sensor**: Fixed issue where the coach's `country` attribute was parsing as `N/A`. The extraction logic now properly checks the `overview.coach` JSON block where these details are nested in certain API responses.

## [1.8.2] - 2026-02-21

### Fixed

- **Match Sensor**: Restored the missing `timestamp` attribute that was accidentally dropped in the previous update.
- **Time Localization**: Enforced strict `GMT+2` formatting for all parsed Match/Fixture timestamps as requested, updating previous changelog references as well.

## [1.8.1] - 2026-02-21

### Fixed

- **Coach Sensor**: Fixed issue where the coach sensor would return `N/A` for certain teams (like Rapid Bucuresti) due to a parsing path issue in the API response.

## [1.8.0] - 2026-02-21

- Added Stadium sensor (Name, City, Capacity, Location).
- Added Coach sensor (Name, Age, Country).
- Added Top Assist sensor.
- Enhanced Match sensor with Opponent Rank and Difficulty proxy.
- Improved data fallback for Top Scorer and Top Rating sensors.

## [1.7.8] - 2026-02-21

### Changed

- **Sensors**: Updated `timestamp` attribute to include the year. New format: **DD/MM/YYYY HH:MM GMT+2** (e.g., "24/02/2026 20:30 GMT+2").

## [1.7.7] - 2026-02-21

### Changed

- **Sensors**: Enhanced `timestamp` attribute to include both date and time (e.g., "24/02 20:30 GMT+2") for a more complete view and easier dashboard integration.

## [1.7.6] - 2026-02-21

### Changed

- **Sensors**: Simplified match timestamps. The `timestamp` attribute now contains the localized time (e.g., "20:30 GMT+2") directly, making it easier to use in Home Assistant cards.
  - Match Sensor: `timestamp` now holds localized time.
  - League Table: `next_time` renamed to `timestamp` for consistency across rows.

## [1.7.5] - 2026-02-21

### Fixed

- **Core**: Fixed `NameError: name 'logging' is not defined` in `sensor.py`. Emergency fix for integration startup failure.

## [1.7.4] - 2026-02-21

### Added

- **Time Localization**: All UTC timestamps (matches, fixtures) are now strictly converted to GMT+2 time.
  - New `local_time` attribute in Match sensor.
  - New `next_time` attribute in League Table rows.

## [1.7.3] - 2026-02-21

### Fixed

- **League Table**: Fixed missing opponent logos in the "Next" column.

# 🏆 FotMob Fixtures: Final Project Walkthrough (v1.7.8)index used for opponent team ID extraction

## [1.7.1] - 2026-02-21

### Fixed

**Form Sensor**:

- Fixed `sensor.team_form` returning `N/A` for all teams.
- Root cause: `teamForm` data lives at `table_container` level (sibling of `data`), not inside `data.table`.
- Both `FotMobTeamFormSensor` and `FotMobLeagueTableSensor` now read from the correct data path.
- League table "Form" column is now populated correctly for all teams.

## [1.7.0] - 2026-02-21

### Added

- **League Table Fetch**: Coordinator now fetches full league table data from FotMob `/api/leagues` endpoint.
- **High-Fidelity Form Data**: Form sensor now merges data from the league API's `teamForm` dictionary.

### Fixed

- **Form Sensor**: Improved fallback logic for extracting form results from multiple data sources.

## [1.6.9] - 2026-02-21

### Added

- **Ultra High-Fidelity League Table**: Implemented multi-list merging strategy to populate "Form" and "Next Match" columns.
- Data merge for separate `form` and `nextOpponent` objects in FotMob API responses.

## [1.6.8] - 2026-02-21

### Added

- **League Table Sensor**: New sensor providing full league standings as a structured attribute.
- **Markdown Table Template**: Example Markdown card template for displaying the league table in dashboards.

### Changed

- Default update interval reduced to 1 minute for near real-time score updates.

## [1.6.7] - 2026-02-20

### Fixed

- Improved error handling when FotMob API returns partial or malformed data.

## [1.6.6] - 2026-02-20

### Fixed

- Fixed sensor crash when team data fields are missing from the API response.

## [1.6.5] - 2026-02-20

### Fixed

- Sensor crash when team data was partially missing or incomplete.

## [1.6.4] - 2026-02-20

### Changed

- Improved Top Scorer and Top Rating sensor reliability with better fallback logic.

## [1.6.3] - 2026-02-20

### Added

- **Top Rating Sensor**: Shows the highest-rated player and their rating.

## [1.6.2] - 2026-02-20

### Added

- **Top Scorer Sensor**: Shows the team's top scorer and their goal count.

## [1.6.1] - 2026-02-20

### Added

- **Matches Played Sensor**: Tracks total matches played in the current season.
- **Team Form Sensor**: Shows recent match results (W/D/L).

## [1.6.0] - 2026-02-20

### Added

- **DataUpdateCoordinator**: Centralized data fetching for efficient API polling.
- **League Position Sensor**: Shows current league standing position.
- **League Points Sensor**: Shows total league points.
- **Transfers Sensor**: Shows recent player transfers (in/out).
- **History Sensor**: Shows historical season results.

## [1.5.1] - 2026-02-20

### Fixed

- HACS compliance fixes for `manifest.json` and `hacs.json`.

## [1.5.0] - 2026-02-20

### Added

- **Config Flow UI**: Full UI-based setup — no YAML configuration needed.
- Team search by name during setup.

### Changed

- Upgraded from YAML-only to config entry-based integration.

## [1.4.0] - 2026-02-20

### Added

- **HACS Support**: Added `hacs.json` for HACS repository compatibility.
- Professional README with installation instructions.

## [1.3.0] - 2026-02-20

### Changed

- **Enhanced Match Sensor**: Match description shown as state with live score support.
- Improved sensor attributes with detailed match information.

## [1.2.0] - 2026-02-20

### Added

- Initial HACS-compliant release.
- Basic next match sensor for FotMob teams.
- `manifest.json` with proper domain and requirements.
