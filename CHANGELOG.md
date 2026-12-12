# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[SemVer](https://semver.org/) with release candidates such as `v0.1.0-rc.1`.

## [Unreleased]

## [v0.2.0-rc.8] - 2026-12-12

### Fixed

- In narrow columns the *Signal tile* card wraps the text below the signal
  to a second line, so the time is no longer cut off.
- The strip of the *Signal tile* card ends on a quarter hour, so its label
  reads "05:00" instead of "05:01".

## [v0.2.0-rc.7] - 2026-12-12

### Fixed

- The *Phase list* card shows a phase with a single share value as "65 %"
  instead of "65-65 %".
- The 25, 50 and 75 % labels of the *Source mix* card stay readable on the
  coloured areas.

## [v0.2.0-rc.6] - 2026-12-12

### Fixed

- The charts of the *Share bars*, *Today and tomorrow* and *Source mix*
  cards have the right size again. In rc.5 they could stay empty or grow
  far too tall.

## [v0.2.0-rc.5] - 2026-12-12

### Fixed

- On narrow cards the *Source mix* chart no longer loses its signal strip
  and time axis, and the charts of the other cards fill the card. The label
  of the greenest time no longer sits on the dashed line that marks now.

## [v0.2.0-rc.4] - 2026-12-12

### Fixed

- Cards no longer reach into the card below them. The *Best time* card
  shows a time tomorrow without breaking it over two lines.

## [v0.2.0-rc.3] - 2026-12-12

### Fixed

- The triangle that marks the greenest time is no longer cut in half at
  the left edge of the charts. On the *Signal tile* it now sits above the
  strip.

### Changed

- Bug reports and feature requests have *Dashboard cards* as an area.

## [v0.2.0-rc.2] - 2026-12-12

### Fixed

- The *Today and tomorrow* and *Source mix* cards no longer grow taller
  with every update.
- The label of the greenest time is no longer cut off at the top of the
  charts.
- The *Phase list* marks the same greenest time as the other cards when it
  is green now.

## [v0.2.0-rc.1] - 2026-12-12

### Added

- **Dashboard cards and badges.** Six cards and two badges come with the
  integration and load by themselves: signal tile, best time, share bars,
  phase list, today and tomorrow, and source mix, plus a signal badge and a
  best time badge. Pick the country in the card editor. After an update,
  reload the page in the browser.
- The *Renewable share* sensor has two new attributes: `forecast_end` and
  `interval_minutes`.

## [v0.1.0] - 2026-12-11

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
- **Solar, wind and other renewable shares.** Solar and wind, each for the
  countries Energy-Charts has them for, and the rest of the renewable share,
  such as hydro and biomass (#13, #17). Together they add up to the
  renewable share. Separate onshore and offshore wind sensors are disabled
  by default.
- **Setup without an account.** Pick the country; an optional postal code is
  sent along for the local-grid signal Energy-Charts plans. A country
  without current data is refused with a message.
- **Stored forecast.** The last forecast is kept across restarts and short
  outages of the API.
- **Diagnostics, debug log and repairs.** Diagnostics and the debug log
  never contain the postal code. A repair issue tells when Energy-Charts
  announces the end of an endpoint.
- The Marketplace (HACS) offers the integration only in the countries it
  supports (#21). Kosovo is not on the list, because the Marketplace (HACS)
  only knows ISO country codes.
- English, German, French, Dutch, Spanish, Italian and Polish translations.
