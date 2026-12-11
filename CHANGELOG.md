# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[SemVer](https://semver.org/) with release candidates such as `v0.1.0-rc.1`.

## [Unreleased]

### Changed

- The Marketplace (HACS) offers the integration only in the countries it
  supports (#21). Kosovo is not on the list, because the Marketplace (HACS)
  only knows ISO country codes.

## [v0.1.0-rc.5] - 2026-12-07

### Added

- **Other renewable share.** A new sensor shows the rest of the renewable
  share after solar and wind: hydro, biomass and the like. With solar and
  wind it adds up to the renewable share (#17).

### Fixed

- The *Wind share* sensor shows a wind power icon instead of the default
  eye (#16).

## [v0.1.0-rc.4] - 2026-12-06

### Added

- **Wind share.** A new sensor shows onshore and offshore wind together. In
  countries without offshore wind it equals the onshore share (#13).

### Changed

- The sensors *Onshore wind share* and *Offshore wind share* are disabled by
  default in new entries (#13). Existing entries keep them; enable or
  disable them on the device page.

## [v0.1.0-rc.3] - 2026-12-06

### Changed

- The diagnostic sensor *Forecast until* is disabled by default in new
  entries. Existing entries keep it.
- The error shown when the forecast cannot be fetched is translated.

### Fixed

- **An API that only sends data older than a day no longer breaks the
  update.** The integration now treats such an answer like a failed fetch.

## [v0.1.0-rc.2] - 2026-12-04

### Added

- French, Dutch, Spanish, Italian and Polish translations.

### Changed

- **Action needed:** the `signal` in the attribute `forecast` and in the
  attributes of the *Greenest time* sensors is now `green`, `yellow`, `red`
  or `grid_congestion` instead of a number. Templates that compare it with
  `2` need `green` instead. The raw number stays in the attribute `code` of
  the *Traffic signal* sensor.
- Home Assistant no longer records the attribute `generated_at`. It changes
  with every fetch, which wrote a new entry for the diagnostic sensor
  *Forecast until* every 15 minutes.

## [v0.1.0-rc.1] - 2026-12-03

### Added

- **Renewable share and traffic signal.** For one European country per
  entry: the share of renewables in the electricity load and the green,
  yellow or red signal of Energy-Charts, for the current quarter hour or
  hour. The forecast is in the attribute `forecast`.
- **Greenest time and next green phase.** Sensors for the greenest time
  still ahead today and in the next 24 hours, and for the start, end and
  length of the next green phase.
- **Binary sensors for automations.** *Green now* is on while the signal is
  green, *Greenest now* when no interval of the next 24 hours has a higher
  share.
- **Solar and wind shares.** Solar, onshore wind and offshore wind, each for
  the countries Energy-Charts has it for.
- **Setup without an account.** Pick the country; an optional postal code is
  sent along for the local-grid signal Energy-Charts plans. A country
  without current data is refused with a message.
- **Stored forecast.** The last forecast is kept across restarts and short
  outages of the API.
- **Diagnostics, debug log and repairs.** Diagnostics and the debug log
  never contain the postal code. A repair issue tells when Energy-Charts
  announces the end of an endpoint.
- English and German translations.
