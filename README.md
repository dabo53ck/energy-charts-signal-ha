<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/energy_charts_signal/brand/dark_logo.png">
    <img src="custom_components/energy_charts_signal/brand/logo.png" alt="Energy-Charts Signal" height="96">
  </picture>
</p>

# Energy-Charts Signal

[![Release](https://img.shields.io/github/v/release/dabo53ck/energy-charts-signal-ha?label=release)](https://github.com/dabo53ck/energy-charts-signal-ha/releases)
[![Marketplace (HACS)](https://img.shields.io/badge/Marketplace%20%28HACS%29-Catalog-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![Validate](https://github.com/dabo53ck/energy-charts-signal-ha/actions/workflows/validate.yml/badge.svg)](https://github.com/dabo53ck/energy-charts-signal-ha/actions/workflows/validate.yml)
[![Tests](https://github.com/dabo53ck/energy-charts-signal-ha/actions/workflows/tests.yml/badge.svg)](https://github.com/dabo53ck/energy-charts-signal-ha/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Home Assistant integration for the electricity traffic signal of
[Energy-Charts](https://www.energy-charts.info) by Fraunhofer ISE. For a
European country, it shows how much of the electricity consumption
renewables cover, now and for the rest of the forecast, with a green, yellow
or red signal and the solar and wind shares. Use it to run appliances when
electricity is greenest.

> [!NOTE]
> **Not affiliated** with or endorsed by Fraunhofer ISE or Energy-Charts.
>
> This integration was written with [Claude](https://claude.ai) (AI-assisted)
> and is reviewed and tested by the maintainer on a live Home Assistant instance.
> See [AI-DECLARATION.md](AI-DECLARATION.md) for details.

## Features

- **Renewable share and traffic signal** for the current quarter hour or
  hour, with the forecast as an attribute.
- **Greenest time** today and in the next 24 hours, and the **next green
  phase** with its length.
- **Solar and wind shares**, each where Energy-Charts has it for the
  country, and the **other renewables** such as hydro and biomass. Separate
  onshore and offshore wind sensors exist but start disabled.
- **Binary sensors** for automations: *Green now* and *Greenest now*.
- **Greenest window** of a length you set, for appliances that run for
  hours: a sensor with its start, a binary sensor that is on while it runs,
  and an action for other lengths and time limits.
- **Day-ahead price**, if you turn it on: the spot market price of your
  bidding zone, and the cheapest time today and in the next 24 hours, also
  in the dashboard cards.
- **Dashboard cards and badges** that come with the integration: seven cards
  and three badges, from a tile to a chart of today and tomorrow.
- **No account or token needed.** One entry per country. 27 countries had
  current data at the last check.
- Keeps the last forecast across restarts and short outages of the API.
- Available in English, German, French, Dutch, Spanish, Italian and Polish.

## Requirements

- Home Assistant 2026.12.0 or newer.
- Internet access to `api.energy-charts.info`.

## Installation

### Marketplace (HACS), recommended

[![Open in the Marketplace (HACS)](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dabo53ck&repository=energy-charts-signal-ha&category=integration)

1. Open the link above, or go to **Settings → Marketplace** and search for **Energy-Charts Signal**.
2. Select **Install**. If Home Assistant asks for a restart, restart it, then
   continue with [Setup](#setup).

### Manual

1. Copy `custom_components/energy_charts_signal` into `/config/custom_components/`.
2. Restart Home Assistant.

## Setup

[![Open your Home Assistant instance and start setting up Energy-Charts Signal.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=energy_charts_signal)

1. **Settings → Devices & services → Add integration → Energy-Charts Signal**.
2. Pick the country. The form suggests the country of your Home Assistant.
3. Optional: enter your postal code (see below).

Add one entry per country. Setup refuses a country the API has no current
data for, with a message.

**Postal code:** Energy-Charts reserves it for a future local-grid signal and
ignores it today. If you enter one, the integration sends it with every
request, so the values become local by themselves once Energy-Charts uses
it. Change or remove it under **Configure** on the entry. The integration
never writes it to the log and removes it from diagnostics.

**Greenest window:** Under **Configure** on the entry, set how long your
appliance runs, in whole quarter hours up to 12 hours (default 2 hours). The
*Greenest window* sensors use that length.

**Day-ahead price:** Off by default. Under **Configure** on the entry, pick
the bidding zone. Denmark, Italy, Norway and Sweden have several zones, and
Germany and Luxembourg share one. North Macedonia has no zone at
Energy-Charts, so its entry does not offer the option. With a zone set, the
entry gets three more sensors (see [Entities](#entities)).

The price is the wholesale price of the day-ahead auction, without taxes,
grid fees or the supplier's margin. Use it to compare hours; your bill adds
those on top. The next day's prices come out around midday. The integration
asks for the prices once an hour, and after midday with every update until
the next day is there. After a failed request it waits for the next hour.
Each request counts against the rate limit of the API, which is why the
option is off by default.

The licence of the prices depends on the zone. For AT, BE, CH, CZ, DE-LU,
DK1, DK2, FR, HU, IT-North, NL, NO2, PL, SE4 and SI it is CC BY 4.0 from
Bundesnetzagentur | SMARD.de. Data of all other zones is for private and
internal use only. The *Day-ahead price* sensor shows the licence of your
zone as an attribute.

## Dashboard cards

The integration comes with seven cards and three badges. Home Assistant
loads them by itself, so you do not have to add a resource. Open **Edit
dashboard → Add card** (or **Add badge**), search for *Energy-Charts Signal*
and pick the country. After you install or update the integration, reload
the page in the browser.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/card-bars-dark.png">
  <img src="docs/images/card-bars-light.png" alt="Share bars card: the next 12 hours as bars in the colours of the traffic signal, with the greenest time marked, the greenest window as a band and the day-ahead price as a line" width="500">
</picture>
</p>

All cards, their options and the YAML names are in
[Dashboard cards](docs/dashboard-cards.md).

## Entities

Energy-Charts publishes one value per quarter hour, for some countries per
hour. Each such step is an *interval*. The *renewable share* is the part of
a country's electricity consumption (the load) that renewables cover in
that interval.

Each entry creates a service device named after the country in the language
of Home Assistant, such as "Energy-Charts Germany". Entity IDs follow that
name, for example `sensor.energy_charts_germany_renewable_share`. In another
language, or with an area in your entity ID format, they differ: in German
the same sensor is `sensor.energy_charts_deutschland_okostromanteil`. Look
them up on the device page before copying the examples below.

| Entity | Unit | Description |
|---|---|---|
| Renewable share | % | Renewable share of the current interval. Can exceed 100 % when a country produces more renewable power than it uses. |
| Traffic signal | | Signal of the current interval: `green`, `yellow`, `red` or `grid_congestion`. See [What the traffic signal means](#what-the-traffic-signal-means). |
| Greenest time today | timestamp | When the interval with the highest share still ahead today starts. |
| Greenest time next 24 h | timestamp | The same for the next 24 hours, as far as the forecast reaches. |
| Next green phase | timestamp | When the signal next turns green. While it is green, this is the phase after the current one. |
| Greenest window | timestamp | Start of the stretch of the set length with the highest average share, starting within the next 24 hours. Once it has started it stays until its end. |
| Solar share | % | Part of the consumption that solar power covers in the current interval. Not available for Norway. |
| Wind share | % | The same for wind power, on land and at sea together. Not available for Czechia and Slovakia. |
| Onshore wind share | % | Only the wind power on land. Not available for Czechia and Slovakia. Disabled by default. |
| Offshore wind share | % | Only the wind power at sea. Only available for Belgium, Denmark, France, Germany, the Netherlands, Poland and Portugal. Disabled by default. |
| Other renewable share | % | The rest of the renewable share: hydro, biomass and geothermal power. Not available for Czechia and Slovakia. |
| Green now | on/off | On while the traffic signal is green. |
| Greenest now | on/off | On when no interval of the next 24 hours has a higher share than the current one. |
| In greenest window | on/off | On while the greenest window is running. |
| Day-ahead price | EUR/kWh | Only with the price turned on. Day-ahead price of the current interval in your bidding zone. |
| Cheapest time today | timestamp | Only with the price turned on. When the interval with the lowest price still ahead today starts. |
| Cheapest time next 24 h | timestamp | The same for the next 24 hours, as far as the known prices reach. |
| Forecast until | timestamp | Diagnostic: end of the forecast. Disabled by default. |
| API connection | on/off | Diagnostic: off while Energy-Charts does not answer or answers with a server error (HTTP 5xx). It stays available when the stored forecast runs out and the other entities go unavailable. If Home Assistant restarts during an outage and the stored forecast has run out, the entry does not load: the sensor is then unavailable too, and the entry shows the reason. |

Home Assistant shows the timestamp sensors as a time or as "in 3 hours". A
sensor is *unknown* when it has nothing to show: *Next green phase* while
the forecast has no green phase, and the *Greenest time* sensors and
*Greenest now* in the last interval of the forecast.
*Greenest window* and *In greenest window* are unknown while no window of
the set length fits into the rest of the forecast.
*Day-ahead price* is unavailable while no price covers the current
interval, and the *Cheapest time* sensors are unknown while no price lies
ahead. The price sensors do not need the signal: when Energy-Charts skips
the next day of the signal or its endpoint fails, the prices still show.

Attributes:

| Entity | Attribute | Content |
|---|---|---|
| Renewable share | `forecast` | List of `{start, share, signal}` from now to the end of the forecast, with `signal` as `green`, `yellow`, `red` or `grid_congestion`. Not recorded in the history. |
| Renewable share | `forecast_end`, `interval_minutes` | Where the forecast ends and how long one interval is (15 or 60 minutes). The dashboard cards use both. `forecast_end` is not recorded. |
| Renewable share | `generated_at` | When the Energy-Charts API produced the answer, usually a few minutes ago. It does not say how old the forecast behind it is. Not recorded. |
| Renewable share | `substitute` | `true` if Energy-Charts filled gaps with values from past years. |
| Traffic signal | `code` | The raw code of the API: `-1`, `0`, `1` or `2`. |
| Greenest time … | `share`, `signal`, `end` | Share, signal (`green`, `yellow`, `red` or `grid_congestion`) and end of that interval. |
| Greenest time … | `window_end` | Until when the sensor looked: midnight, or 24 hours after the start of the current quarter hour. |
| Greenest time … | `window_complete` | `true` when the forecast covers that whole time. `false` when it ends earlier; a greener time can then still show up once the forecast grows. |
| Next green phase | `end`, `duration_minutes` | End and length of the phase. |
| Greenest window | `end`, `share`, `duration_minutes` | End of the window, its average share and its length. |
| In greenest window | `until` | End of the running window. |
| Day-ahead price | `forecast` | List of `{start, price}` from now to the last known price, in EUR/kWh. Not recorded. |
| Day-ahead price | `zone`, `license` | The bidding zone and the licence of its prices as the API states it. `license` is not recorded. |
| Cheapest time … | `price`, `end` | Price and end of that interval. |
| Cheapest time … | `window_end`, `window_complete` | As for the *Greenest time* sensors. Until the next day's prices are out, *Cheapest time next 24 h* only covers the rest of today (`window_complete: false`). |
| Solar, wind, other shares | `forecast` | List of `{start, share}`. Not recorded. |
| Green now | `until` | End of the current green phase. |
| Forecast until | `generated_at` | The same as for *Renewable share*. Not recorded. |
| Greenest now | `share`, `best_share_24h` | Share now and the best share in the next 24 hours. |

Times in attributes are in the time zone of Home Assistant.

### When the values change

The integration fetches the signal every 15 minutes and the solar and wind
shares with it. The day-ahead price, if turned on, follows its own rhythm
(see [Setup](#setup)). The entities move on to the next interval on the
quarter hour without a new fetch. Countries with hourly data change on the
hour.

The forecast usually runs to midnight. Energy-Charts adds the next day at a
different time for each country (see
[When the next day arrives](docs/how-it-works.md#when-the-next-day-arrives)).
Until then, *Greenest time next 24 h* only covers the rest of today
(`window_complete: false`).

### What the traffic signal means

| State | Meaning |
|---|---|
| `green` | High renewable share for this country |
| `yellow` | Average share |
| `red` | Low share |
| `grid_congestion` | Red because the grid is congested |

Energy-Charts sets the signal per country and relative to what is usual
there, so the same share can be green in one country and red in another.
It does not publish the thresholds and moves them. Examples are in
[The traffic signal](docs/how-it-works.md#the-traffic-signal).

For a threshold of your own, use the **Threshold** helper (**Settings →
Devices & services → Helpers → Create helper → Threshold**) on the
*Renewable share* sensor.

### Which entity for an automation?

| You want to | Use |
|---|---|
| Run something at the best time of the day | *Greenest now* or *Greenest time today* |
| Run something whenever the share is high enough for you | A **Threshold** helper on *Renewable share* |
| Know whether the share is high for your country | *Traffic signal* or *Green now* |
| Run an appliance that runs for hours in the greenest stretch | *In greenest window* |

Do not build an automation on the traffic signal alone. In a week with
little wind and sun it stays red for days, and an automation waiting for
green never runs. *Greenest now* still turns on for the best hours of each
day. In a check for Germany, the forecast picked the best hours well (see
[How good the forecast is](docs/how-it-works.md#how-good-the-forecast-is)).

### Green now or Greenest now?

*Green now* follows the traffic signal. *Greenest now* compares the current
share with the forecast.

| | Green now | Greenest now |
|---|---|---|
| On when | the traffic signal is green | no interval of the next 24 hours has a higher share than the current one |
| Compares with | what is usual for the country (set by Energy-Charts) | the forecast for the next 24 hours |
| Question | Is electricity unusually green right now? | Would waiting get me greener electricity? |

Use *Green now* for things that can run whenever electricity is green, such
as heating water. Where the signal is rarely green, use a Threshold helper
instead. Use *Greenest now* for something that has to run today anyway, so
it runs at the best time still ahead. As long as the forecast ends at
midnight, *Greenest now* compares only with the rest of today. More in
[Green now and Greenest now](docs/how-it-works.md#green-now-and-greenest-now).

### Greenest time or greenest window?

*Greenest time* names the single greenest interval of 15 minutes or an hour.
An appliance that starts there and runs for two hours can run on into hours
with a much lower share. *Greenest window* looks at the average over the
whole run, so it often starts a bit earlier. Set its length to how long your
appliance runs. Once the window has started it stays until its end, even if
a newer forecast finds a better one later, so an automation that started the
appliance does not see it jump. For other lengths or time limits, use the
action [Find greenest window](#find-greenest-window).

### Solar and wind

The solar and wind shares are parts of the renewable share. *Other
renewable share* is the rest: renewable share minus solar and wind. In
Germany that is mostly biomass, in Austria and Norway hydro. Together the
three add up to the renewable share, give or take a few tenths of a
percentage point right after new data comes out. A sensor exists only where
Energy-Charts has the data for the country (see the entity table above),
and it appears with its first data. To see onshore and offshore wind
separately, enable those two sensors on the device page.

Solar shows 0 % after sunset. Where the wind data ends early, the wind and
other shares are unavailable until it continues. Details are in
[Where the values come from](docs/how-it-works.md#where-the-values-come-from).

### Countries

Energy-Charts can add or change countries at any time.

| Data | Countries |
|---|---|
| Every 15 minutes | Austria, Croatia, Czechia, Denmark, Estonia, Finland, France, Germany, Hungary, Italy, Lithuania, Luxembourg, Netherlands, Norway, Poland, Romania, Spain, Sweden |
| Every hour | Belgium, Bulgaria, Greece, Latvia, Montenegro, North Macedonia, Portugal, Slovakia, Switzerland |
| Only past hours | Slovenia (the values arrive about an hour late, none for the current hour) |
| No data yet | Bosnia and Herzegovina, Cyprus, Georgia, Ireland, Kosovo, Moldova, Serbia, Ukraine, United Kingdom |

Slovenia and the countries without data are in the list, but setup refuses
them until Energy-Charts sends data for the current time.

## Actions

### Find greenest window

`energy_charts_signal.find_greenest_window` finds the stretch of a given
length with the highest average share in the forecast and returns it, for a
script or an automation with a response variable.

| Field | Required | What it does |
|---|---|---|
| `config_entry_id` | yes | The entry of the country. |
| `duration` | yes | How long the appliance runs, from 15 minutes to 24 hours, for example `"03:00:00"`. |
| `start_after` | no | The window starts at this time or later. Default: now. |
| `end_before` | no | The window ends at this time or earlier. Default: the end of the forecast. |

The response has `start`, `end` and `share` of the window, all `null` when
no window fits into the forecast, plus `duration_minutes` and
`forecast_end`. In the action editor you pick the country; in YAML,
`config_entry_id` is the ID of the entry, which is in the address of the
entry's page.

Find the greenest 4 hours to charge the car before 7:00 tomorrow and send
them:

```yaml
actions:
  - action: energy_charts_signal.find_greenest_window
    data:
      config_entry_id: 01JEXAMPLEENTRY00000000000
      duration: "04:00:00"
      end_before: "{{ today_at('07:00') + timedelta(days=1) }}"
    response_variable: window
  - condition: template
    value_template: "{{ window.start is not none }}"
  - action: notify.notify
    data:
      message: >
        Charge the car from
        {{ as_timestamp(window.start) | timestamp_custom('%H:%M') }}
        ({{ window.share }} % renewable).
```

## Examples

The entity IDs are those of an English Home Assistant with the entry
"Energy-Charts Germany". Replace them with yours.

Run the washing machine at the best time still ahead, once it is loaded
(`input_boolean.washing_machine_loaded` is a toggle helper you create):

```yaml
triggers:
  - trigger: state
    entity_id:
      - binary_sensor.energy_charts_germany_greenest_now
      - input_boolean.washing_machine_loaded
    to: "on"
conditions:
  - condition: state
    entity_id:
      - binary_sensor.energy_charts_germany_greenest_now
      - input_boolean.washing_machine_loaded
    state: "on"
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.washing_machine
  - action: input_boolean.turn_off
    target:
      entity_id: input_boolean.washing_machine_loaded
```

Start the dishwasher in the greenest window once it is loaded. Set the
window length under **Configure** to how long the programme runs:

```yaml
triggers:
  - trigger: state
    entity_id:
      - binary_sensor.energy_charts_germany_in_greenest_window
      - input_boolean.dishwasher_loaded
    to: "on"
conditions:
  - condition: state
    entity_id:
      - binary_sensor.energy_charts_germany_in_greenest_window
      - input_boolean.dishwasher_loaded
    state: "on"
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.dishwasher
  - action: input_boolean.turn_off
    target:
      entity_id: input_boolean.dishwasher_loaded
```

Start the dishwasher when the renewable share rises above 50 %:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.energy_charts_germany_renewable_share
    above: 50
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.dishwasher
```

Send the greenest time of the day every morning (nothing is sent while the
sensor is unknown):

```yaml
triggers:
  - trigger: time
    at: "07:00:00"
conditions:
  - condition: template
    value_template: "{{ has_value('sensor.energy_charts_germany_greenest_time_today') }}"
actions:
  - action: notify.notify
    data:
      message: >
        Greenest time today:
        {{ as_timestamp(states('sensor.energy_charts_germany_greenest_time_today'))
           | timestamp_custom('%H:%M') }},
        {{ state_attr('sensor.energy_charts_germany_greenest_time_today', 'share') }} %
```

## What's next

Planned, without a date:

- **Hydro, biomass and geothermal one by one.** *Other renewable share*
  puts them together. Separate sensors, disabled by default, would help in
  countries like Norway or Austria, where hydro is most of the renewable
  share. Energy-Charts has these only as measured values about an hour old,
  without a forecast.

Ideas are welcome as a
[feature request](https://github.com/dabo53ck/energy-charts-signal-ha/issues/new/choose).

## Troubleshooting

- **"Failed setup, will retry" with "Energy-Charts is not available at the
  moment (… HTTP 503)":** Energy-Charts has an outage. Its API answers every
  request with a server error, for all countries and for every other tool
  that uses it, so the integration cannot fix this. Home Assistant tries
  again by itself and loads the entries once the API answers; you do not
  need to restart Home Assistant or reinstall the integration. An entry
  whose stored forecast still covers the current interval stays loaded and
  shows *API connection* as off. "Energy-Charts does not answer" means no
  answer came at all: first check that Home Assistant can reach the
  internet. Energy-Charts has no status page. If an outage lasts longer
  than a day, use the contact details on energy-charts.info.
- **"Energy-Charts has no data for this country at the moment":** the API
  sends no data for it, or none for the current time. See the country table
  above; try again later.
- **Entities unavailable:** Home Assistant could not reach the API for
  longer than the stored forecast lasts, or the forecast does not cover the
  current interval (some countries end early), or Energy-Charts skipped the
  next day (see [Known limitations](#known-limitations)). If *API
  connection* is off, Energy-Charts has an outage or does not answer. If it
  is unavailable too, or missing, the entry did not load, for example after
  a restart during an outage. The integration page then shows the reason
  next to "Failed setup, will retry". Otherwise turn on debug logging (see
  below): the log then says why the values are missing.
- **Next green phase is unknown, Green now never turns on:** the forecast
  has no green phase. The signal can stay red or yellow for a whole day or
  longer. *Greenest now* and the *Greenest time* sensors still work.
- **Log line "Update failed, keeping the previous forecast":** a fetch
  failed, and the entities show the stored forecast while it covers the
  current interval. With the day-ahead price on, the line can say "only the
  day-ahead price covers the current interval" instead: the signal entities
  are unavailable, and the price sensors keep working.
  The line is a warning. When Energy-Charts is down or does not answer, it
  is only logged at info level, which Home Assistant hides by default. A
  note in brackets at the end then names the outage, and *API connection*
  is off. Once fetches succeed, "Updates work again" follows, also at info
  level.
- **Solar or wind share unavailable or missing:** the separate fetch of
  these shares failed, their data ends before the current interval, or
  Energy-Charts has no such data for the country. The renewable share and
  the signal are unaffected.
- **Day-ahead price unavailable, or the Cheapest time sensors unknown:** the
  fetch of the prices failed and no stored price covers the current
  interval, or no price lies ahead. **Download diagnostics** shows under
  `prices` whether the last fetch failed and where the known prices end.
- **Repair "Energy-Charts will shut down the … endpoint":** Energy-Charts
  marked an endpoint this integration uses as deprecated. It keeps working
  for at least six months. Watch for an update of the integration.
- **A card is missing in the card picker, or a card says "Custom element
  doesn't exist":** reload the page in the browser after installing or
  updating the integration. For Google Cast, see
  [Dashboard cards](docs/dashboard-cards.md#google-cast).
- **Diagnostics:** the integration entry offers **Download diagnostics**.
  The integration removes the postal code from the file.
- **Debug logging:** enable it on the integration entry, or add
  `custom_components.energy_charts_signal: debug` under `logger:` → `logs:`
  in `configuration.yaml`. The log shows each request with its HTTP status
  and duration, what the answer covered, and why values were kept or are
  unavailable. Each line names the country; a price request names its
  bidding zone instead. The postal code never appears, only whether one was
  sent, so the log can be shared as it is.

## Known limitations

- The values apply to a whole country. The postal code has no effect yet.
- The traffic signal can stay red for days or weeks, see
  [Which entity for an automation?](#which-entity-for-an-automation)
- The shown share is a forecast. It was about 2 percentage points above the
  measured value in a check, and the values for the next day can move by
  more than ten percentage points between afternoon and evening (see
  [How good the forecast is](docs/how-it-works.md#how-good-the-forecast-is)).
- Energy-Charts sometimes skips the next day for a country. From midnight
  until the data arrives, that country's sensors are unavailable, sometimes
  for most of the day.
- The API limits requests per IP address. With many entries behind one IP,
  it now and then refuses a fetch of the solar and wind shares; they keep
  their last values until the next fetch 15 minutes later.
- Where grid fees change with the time of day, the cheapest hour on the
  market is not always the cheapest hour on a dynamic tariff.

## Removal

1. **Settings → Devices & services → Energy-Charts Signal** → three-dot menu
   of the entry → **Delete**. This also deletes its stored forecast.
2. Optional: **Settings → Marketplace** → **Energy-Charts Signal** →
   three-dot menu → **Uninstall**, then restart Home Assistant. After a
   manual installation, delete the folder
   `custom_components/energy_charts_signal` instead.

## License

[MIT](LICENSE)

The data: [Energy-Charts](https://www.energy-charts.info) by Fraunhofer ISE,
licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
attribution "energy-charts.info". Every entity except the price sensors
carries this attribution.
The day-ahead prices have their own licence for each bidding zone (see
[Setup](#setup)), and the price sensors name it in their attribution.
