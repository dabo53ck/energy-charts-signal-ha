# Dashboard cards

Back to the [README](../README.md).

The integration comes with seven cards and three badges. Home Assistant loads
them by itself, so you do not have to add a resource. After you install or
update the integration, reload the page in the browser (on Home Assistant
2026.3 sometimes twice).

## Add a card

Open the dashboard, select **Edit dashboard → Add card** (or **Add badge**)
and search for *Energy-Charts Signal*. Then pick the country, and the card
finds its sensors by itself, even after you rename them. Tap a card or badge
to open the details of its sensor.

## Cards

| Card | Default size | Smallest | What it shows |
|---|---|---|---|
| *Signal tile* | 6 × 1 | 6 × 1 | Signal and share now, and when it turns green next. With *Show the next 12 hours as a strip* it gets a coloured strip (6 × 2). |
| *Best time* | 6 × 2 | 6 × 2 | The greenest time ahead with its share and signal, and how long until then. |
| *Share bars* | 12 × 4 | 6 × 4 | The next 12 or 24 hours as bars: the height is the share and the colour the signal. The greenest time is marked. |
| *Phase list* | 12 × 4 | 6 × 3 | The coming green, yellow and red phases with their times and shares. |
| *Today and tomorrow* | 12 × 7 | 12 × 7 | Today and tomorrow as bars, with the past part of today dimmed. Below them the next green phase, the greenest time and where the forecast ends. |
| *Source mix* | 12 × 7 | 9 × 6 | Solar, wind and other renewables for the next 24 hours, with the renewable share as a line and the signal as a strip. |
| *Day-ahead price* | 12 × 4 | 6 × 3 | The day-ahead price of the next 12 or 24 hours as bars: the height is the price and the colour the signal at that time, so green and cheap times show together. The cheapest time is marked, and a card wide enough for it names the licence of the prices below the chart. |

The sizes are columns × rows of a sections dashboard. You can resize most
cards down to their smallest size, the size their content needs. Home
Assistant keeps a card at least that large, even when a smaller size is set.
Where the forecast ends, the charts are hatched and say so. A small triangle
marks the greenest time ahead; it is the same time as the one of the
*Greenest time* sensors, so cards and automations agree.

When the *Greenest window* sensor has a window, the *Share bars*, *Today and
tomorrow* and *Day-ahead price* charts show it as a light green band, and
the *Phase list* names it below the phases.

With the day-ahead price turned on for the country (see
[Setup](../README.md#setup)), other cards show it as well. *Share bars* and
*Today and tomorrow* draw the price as a line over the bars, on its own
scale, with a dot at the cheapest time, and name the price now and the
cheapest time below the chart. When the *Signal tile* is wide enough, it
puts the price now in its second line, and the *Best time* card adds the
cheapest time to its bottom line. To leave the price out of a card, turn off
its option *Show the day-ahead price*. While the price is off, the
*Day-ahead price* card says where to turn it on.

### Signal tile

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/card-tile-dark.png">
  <img src="images/card-tile-light.png" alt="Signal tile card, without and with the strip of the next 12 hours" width="500">
</picture>

### Best time

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/card-best-time-dark.png">
  <img src="images/card-best-time-light.png" alt="Best time card: the greenest time ahead with its share and signal" width="260">
</picture>

### Share bars

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/card-bars-dark.png">
  <img src="images/card-bars-light.png" alt="Share bars card: the next 12 hours as bars, with the greenest time marked, the greenest window as a band and the day-ahead price as a line" width="500">
</picture>

### Phase list

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/card-phases-dark.png">
  <img src="images/card-phases-light.png" alt="Phase list card: the coming green, yellow and red phases" width="500">
</picture>

### Today and tomorrow

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/card-two-day-dark.png">
  <img src="images/card-two-day-light.png" alt="Today and tomorrow card: two bar charts with the past part of today dimmed" width="500">
</picture>

### Source mix

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/card-sources-dark.png">
  <img src="images/card-sources-light.png" alt="Source mix card: solar, wind and other renewables for the next 24 hours" width="500">
</picture>

### Day-ahead price

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/card-price-dark.png">
  <img src="images/card-price-light.png" alt="Day-ahead price card: the price of the next 24 hours as bars in the colours of the signal, with the cheapest time marked" width="500">
</picture>

## Badges

| Badge | What it shows |
|---|---|
| *Signal* | Signal and share now, optionally with the country name. |
| *Best time* | The greenest time ahead, or *Greenest now*. |
| *Price* | The day-ahead price now and the cheapest time of the next 24 hours. Shows *Off* while the price is turned off. |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/badges-dark.png">
  <img src="images/badges-light.png" alt="The signal badge and the best time badge" width="300">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/badge-price-dark.png">
  <img src="images/badge-price-light.png" alt="The price badge: the price now and the cheapest time" width="290">
</picture>

## Options

| Option | Card | Default | What it does |
|---|---|---|---|
| `device` | all | first country | The device of the country. |
| `show_strip` | Signal tile | `false` | Adds the strip of the next 12 hours. |
| `hours` | Share bars, Day-ahead price | `12`, `24` | Shows the next `12` or `24` hours. |
| `max_phases` | Phase list | `4` | How many phases the list shows at most, from 2 to 10. A card too low for them shows fewer. |
| `show_price` | Signal tile, Best time, Share bars, Today and tomorrow | `true` | Shows the day-ahead price when it is turned on for the country. |
| `show_name` | Signal badge, Best time badge, Price badge | `true`, `false`, `false` | Shows the country name. |
| `show_share` | Signal badge | `true` | Shows the renewable share next to the signal. |

## YAML

In YAML, `device` is the device ID of the country; without it, a card shows
the first country:

```yaml
type: custom:energy-charts-signal-bars-card
hours: 24
```

| Card or badge | Type |
|---|---|
| Signal tile | `custom:energy-charts-signal-tile-card` |
| Best time | `custom:energy-charts-signal-best-time-card` |
| Share bars | `custom:energy-charts-signal-bars-card` |
| Phase list | `custom:energy-charts-signal-phases-card` |
| Today and tomorrow | `custom:energy-charts-signal-two-day-card` |
| Source mix | `custom:energy-charts-signal-sources-card` |
| Day-ahead price | `custom:energy-charts-signal-price-card` |
| Signal badge | `custom:energy-charts-signal-badge` |
| Best time badge | `custom:energy-charts-signal-best-time-badge` |
| Price badge | `custom:energy-charts-signal-price-badge` |

## Google Cast

Google Cast only loads dashboard resources, not the file the integration
adds by itself. For Cast, add
`/energy_charts_signal/energy-charts-signal-cards.js` as a resource of the
type *JavaScript module* under **Settings → Dashboards → Resources**.
