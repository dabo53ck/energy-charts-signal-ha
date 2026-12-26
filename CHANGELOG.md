# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[SemVer](https://semver.org/) with release candidates such as `v0.1.0-rc.1`.

## [Unreleased]

## [v0.3.1-rc.2] - 2026-12-26

### Changed

- **Action needed:** the integration now requires Home Assistant 2026.12 or
  newer. Update Home Assistant before you install this version.
- **An outage of Energy-Charts is no longer logged as a warning or error.**
  HTTP 5xx, timeouts and connection errors are now logged at info level,
  which Home Assistant hides by default. *API connection* still shows the
  outage. Other errors stay warnings or errors.
- Tests and CI: the tests only use Home Assistant's own test package.

## [v0.3.1-rc.1] - 2026-12-25

### Added

- **API connection sensor.** A new diagnostic binary sensor per entry is
  off while Energy-Charts does not answer or answers with a server error
  (HTTP 5xx). It stays available when the kept forecast is over and the
  other entities go unavailable.

### Changed

- **Clearer message when Energy-Charts is down.** On HTTP 5xx, timeouts and
  connection errors, the reason shown for "Failed setup, will retry" and
  the log warning now say that the outage is at Energy-Charts, not in the
  integration, and that Home Assistant tries again by itself. Other errors
  keep the old message. Before Home Assistant 2026.9, the setup message is
  always in English.
- The word "Signal" in the logo is now green, like the house.
- Tests and CI: the tests install the habluetooth version that Home
  Assistant pins, so a new habluetooth release no longer breaks them.

## [v0.3.0] - 2026-12-15

### Added

- **Greenest window.** For appliances that run for hours, the sensor
  *Greenest window* shows the start of the stretch with the highest average
  share, and *In greenest window* is on while it runs. Set the run time
  under **Configure** (default 2 hours). The action *Find greenest window*
  accepts any length from 15 minutes to 24 hours, plus a start and an end
  limit. The *Share bars* and *Today and tomorrow* cards show the window as
  a band, and the *Phase list* names it (#26). The new *Day-ahead price*
  card shows the band as well.
- **Day-ahead price as an option.** Under **Configure**, pick the bidding
  zone of the country (off by default). The entry then gets *Day-ahead
  price* per kWh with the prices of today and tomorrow, and *Cheapest time
  today* and *Cheapest time next 24 h*. It is the wholesale price without
  taxes, grid fees or margins, and its licence depends on the zone (#27).
  The dashboard cards show the price too: a new *Day-ahead price* card and
  *Price* badge, a price line in *Share bars* and *Today and tomorrow*, the
  price now in the *Signal tile* and the cheapest time in the *Best time*
  card.

### Changed

- While now is the greenest time, the *Best time* card says until when, for
  example "until 22:30", instead of "Greenest now" again.
- Cards keep the size their content needs: *Signal tile* and *Best time* at
  least 6 columns, *Share bars* 4 rows, *Phase list* 3 rows, *Today and
  tomorrow* the full width and 7 rows, *Source mix* 6 rows. A card set
  smaller on a dashboard grows to that size. In narrow cards, the *Phase
  list* shows only as many phases as fit and leaves out "Forecast until".

### Fixed

- In the *Phase list* the signal word no longer runs into the share when the
  times are long, and "Forecast until" is left out when the last row already
  ends there.
- Time ranges such as *Next green* name the day only once and show midnight
  as 24:00, for example "tomorrow 22:00-24:00".
- In narrow cards the labels in the charts stay inside the card, and in
  *Today and tomorrow* values such as "78 %" no longer break across two
  lines.

## [v0.2.0] - 2026-12-12

### Added

- **Dashboard cards and badges.** Six cards and two badges come with the
  integration and load by themselves: signal tile, best time, share bars,
  phase list, today and tomorrow, and source mix, plus a signal badge and a
  best time badge. Pick the country in the card editor. After an update,
  reload the page in the browser.
- The *Renewable share* sensor has two new attributes: `forecast_end` and
  `interval_minutes`.

### Changed

- Bug reports and feature requests have *Dashboard cards* as an area.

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
