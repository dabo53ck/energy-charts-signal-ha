# How it works

Background to the [README](../README.md).

## Where the values come from

The integration asks two endpoints of the
[Energy-Charts API](https://api.energy-charts.info) every 15 minutes:

| Endpoint | Gives |
|---|---|
| `/v2/signal` | Renewable share and traffic signal, from midnight to the end of the forecast |
| `/ren_share_forecast` | Solar, onshore wind and offshore wind shares, and its own renewable share |

With the day-ahead price turned on, it also asks `/v2/price` for today and
tomorrow of the chosen bidding zone, once an hour and after midday with
every update until the next day's prices are there. It asks even while the
signal endpoint fails. If the price request fails, the price sensors keep
the stored prices and the next try waits an hour; the other sensors do not
depend on the prices. The API documents the prices in EUR/MWh, and the
integration divides them by 1000 for EUR/kWh. The Ukrainian zone UA-IPS
answers in UAH/MWh, so the integration takes the currency from the answer.

*Other renewable share* is the renewable share of the second endpoint minus
solar and wind. Energy-Charts updates the two endpoints at different times,
so right after new data comes out, solar, wind and other can add up to a
few tenths of a percentage point more or less than the *Renewable share*
sensor. With the next update the two agree again.

If the second fetch fails, the solar, wind and other shares keep their last
values while those cover the current interval. The renewable share and the
signal do not depend on it.

Energy-Charts ends the solar data after sunset, and the integration shows
0 % for the rest of the day. Wind data can end early as well: Portugal's
offshore wind covers only the first hours of the day. After that, the
offshore sensor is unavailable, and so are the wind share and the other
renewable share, because a sum without offshore wind would be wrong.

## When the next day arrives

In most countries the forecast ends at midnight until Energy-Charts adds
the next day. When that happens depends on the country, and the time can
move by two hours or more from one day to the next:

| Group | Countries | Next day available |
|---|---|---|
| Once a day | all countries not named below | between morning and late evening, sometimes only after midnight |
| At night | Spain, Greece, Norway | in the early hours, so the forecast covers tomorrow from then on |
| Two days ahead | Austria | around midday, for the day after tomorrow |
| A few hours at a time | Finland, Lithuania | a few more hours every one and a half to two hours; the whole day is there by midday (Finland) or in the afternoon (Lithuania) |

Until the next day arrives, *Greenest time next 24 h* and *Greenest now*
only see the rest of today and `window_complete` is `false`, so in the
evening a greener time after midnight can still show up.

Sometimes a country gets no next day at all and the data only arrives in
the course of that day. Its sensors are then unavailable from midnight
until the data is there.

## The traffic signal

Energy-Charts sets the signal per country and relative to what is usual
there. It does not publish the thresholds and moves them. In Germany the
border between red and yellow moved from about 39 % to about 43 % within
a week. The same share can be green in one country and red in another: on
the same day, a share of 47 % was red in Croatia while 22 % was green in
Hungary. In some countries the bands of yellow and red overlap by one or
two percentage points, so the same share can be yellow at one time and red
at another.

In a week with little wind and sun the signal stays red. In Germany it was
red for five days without a break, so an automation waiting for green never
ran. *Greenest now* still turned on for the best hours of each of those
days.

## Green now and Greenest now

*Green now* follows the traffic signal. *Greenest now* compares the current
share with the forecast for the next 24 hours. The two often differ: on a
day with a red signal throughout, *Green now* stays off while *Greenest
now* still turns on for the best interval of that day. On a green day,
*Green now* is on for hours while *Greenest now* waits for the peak.

As long as the forecast ends at midnight, *Greenest now* compares only with
the rest of today. When several intervals share the highest value, it is on
in each of them.

## How good the forecast is

A check for Germany over two weeks compared the forecast with what
Energy-Charts measured afterwards:

- The four hours a day that the forecast of the day before named as best
  had a renewable share of 45.8 %, close to the 46.0 % of the four hours
  that really were best. The average of all hours was 34.9 %.
- The shown share was about 2 percentage points above the measured one.
- The values for the next day can move by more than ten percentage points
  between afternoon and evening, when Energy-Charts updates the forecast.

The check covers one country and two weeks in winter. Other countries and
seasons can behave differently.
