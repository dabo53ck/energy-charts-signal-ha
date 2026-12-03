# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[SemVer](https://semver.org/) with release candidates such as `v0.1.0-rc.1`.

## [Unreleased]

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
