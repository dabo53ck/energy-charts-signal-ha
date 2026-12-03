# Test fixtures

Real, unchanged answers of the Energy-Charts API (`api.energy-charts.info`),
fetched on 2026-12-03 between 16:45 and 16:57 (Central European Time).

- `signal_<country>.json`: `GET /v2/signal?country=<country>`.
  - `de`, `at`: 15-minute intervals; `at` already reaches two days ahead.
  - `be`, `gr`: hourly intervals up to the end of the next day.
  - `si`: hourly, and the forecast ended in the afternoon.
  - `uk`: no data (`data` is empty).
- `sources_<country>.json`: `GET /ren_share_forecast?country=<country>`
  (version 1, solar and wind shares).
  - `solar_share` is shorter than `unix_seconds`: it ends after the last
    sunset of the forecast.
  - `at` has no offshore wind (`wind_offshore_share` is `null`).

Tests change copies of these answers in memory where they need values the
real answers do not have (green signal in Germany, grid congestion, a
deprecated endpoint).

The data: [energy-charts.info](https://www.energy-charts.info) (Fraunhofer ISE),
licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
