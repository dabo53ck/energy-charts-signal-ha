/*
 * Energy-Charts Signal: dashboard cards and badges.
 *
 * The integration serves this file and Home Assistant loads it on every page
 * (see frontend.py), so no dashboard resource is needed. Plain ES module
 * without a build step or dependencies.
 *
 * Every card and badge is configured with one device (a country). It finds
 * the entities of that device through the entity registry (platform and
 * translation key), so renamed entity IDs keep working.
 *
 * Icons: Material Design Icons by Pictogrammers (Apache License 2.0).
 */

const DOMAIN = "energy_charts_signal";
const TEXT_PREFIX = `component.${DOMAIN}.selector.card_text.options.`;

// English texts, used until the translations of the integration are loaded.
// The same keys are in strings.json under selector.card_text.
const EN = {
  now: "Now",
  today: "Today",
  tomorrow: "Tomorrow",
  next_green: "Next green {time}",
  next_green_for: "for {duration}",
  green_until: "Green until {time}",
  green_until_at_least: "Green until at least {time}",
  greenest_at: "Greenest {time}",
  greenest_now: "Greenest now",
  until: "until {time}",
  greenest_today: "Greenest time today",
  greenest_24h: "Greenest time next 24 h",
  greenest_until: "Greenest time until {time}",
  greenest_time: "Greenest time",
  next_green_phase: "Next green phase",
  no_green_phase: "No green phase in the forecast",
  forecast_until: "Forecast until {time}",
  greenest_window: "Greenest {duration} window: {time}",
  no_forecast_yet: "No forecast yet",
  solar: "Solar",
  wind: "Wind",
  other: "Other",
  renewable_share: "Renewable share",
  data_credit: "Data: Energy-Charts (Fraunhofer ISE), CC BY 4.0",
  select_country: "Select a country of Energy-Charts Signal.",
  editor_device: "Country",
  editor_show_name: "Show the country name",
  editor_show_share: "Show the renewable share",
  editor_show_strip: "Show the next 12 hours as a strip",
  editor_hours: "Hours shown",
  editor_max_phases: "Rows shown",
  editor_show_price: "Show the day-ahead price",
  price: "Price",
  cheapest_at: "Cheapest {time}",
  cheapest_24h: "Cheapest time next 24 h",
  no_price: "Turn on the day-ahead price under Configure on the entry.",
};

// Signal colours of the brand; the dark variants are lighter for dark themes.
const COLORS = {
  light: { green: "#23a05a", yellow: "#edb200", red: "#d9443f" },
  dark: { green: "#3cc274", yellow: "#f5c21b", red: "#ee5a52" },
};
const SOURCE_COLORS = {
  light: { solar: "#ff9800", wind: "#2196f3", other: "#8e5bd9" },
  dark: { solar: "#ffa726", wind: "#42a5f5", other: "#a77ee8" },
};

const ICONS = {
  green:
    "M12,9A2,2 0 0,1 10,7C10,5.89 10.9,5 12,5C13.11,5 14,5.89 14,7A2,2 0 0,1 12,9M12,14A2,2 0 0,1 10,12C10,10.89 10.9,10 12,10C13.11,10 14,10.89 14,12A2,2 0 0,1 12,14M12,19A2,2 0 0,1 10,17C10,15.89 10.9,15 12,15C13.11,15 14,15.89 14,17A2,2 0 0,1 12,19M20,10H17V8.86C18.72,8.41 20,6.86 20,5H17V4A1,1 0 0,0 16,3H8A1,1 0 0,0 7,4V5H4C4,6.86 5.28,8.41 7,8.86V10H4C4,11.86 5.28,13.41 7,13.86V15H4C4,16.86 5.28,18.41 7,18.86V20A1,1 0 0,0 8,21H16A1,1 0 0,0 17,20V18.86C18.72,18.41 20,16.86 20,15H17V13.86C18.72,13.41 20,11.86 20,10Z",
  signal:
    "M20 10H17V8.86C18.72 8.41 20 6.86 20 5H17V4C17 3.45 16.55 3 16 3H8C7.45 3 7 3.45 7 4V5H4C4 6.86 5.28 8.41 7 8.86V10H4C4 11.86 5.28 13.41 7 13.86V15H4C4 16.86 5.28 18.41 7 18.86V20C7 20.55 7.45 21 8 21H16C16.55 21 17 20.55 17 20V18.86C18.72 18.41 20 16.86 20 15H17V13.86C18.72 13.41 20 11.86 20 10M15 19H9V5H15V19M12 18C12.83 18 13.5 17.33 13.5 16.5S12.83 15 12 15 10.5 15.67 10.5 16.5 11.17 18 12 18M12 13.5C12.83 13.5 13.5 12.83 13.5 12S12.83 10.5 12 10.5 10.5 11.17 10.5 12 11.17 13.5 12 13.5M12 9C12.83 9 13.5 8.33 13.5 7.5S12.83 6 12 6 10.5 6.67 10.5 7.5 11.17 9 12 9Z",
  congestion:
    "M22.1 21.5L2.4 1.7L1.1 3L6.1 8H5.4L4.1 10.5L5.9 11.4L6.6 10H8.1L9.1 11L6.2 22H8.3L8.5 21.1L12 15.9L15.5 21.1L15.7 22H17.8L17 18.8L20.9 22.7L22.1 21.5M9.3 18.1L10.5 13.6L11.4 14.9L9.3 18.1M14.7 18.1L12.6 15L12.8 14.7L14.1 16L14.7 18.1M14.2 11H14.9L15.1 11.9L14.2 11M14.1 8H18.6L19.9 10.6L18.1 11.5L17.4 10H13.2L10.2 7L10.7 5H13.3L14.1 8M8.4 5.2L6.9 3.7L7.8 2H16.3L17.6 4.5L15.8 5.4L15 4H9L8.4 5.2Z",
  clock:
    "M23.5 17L18.5 22L15 18.5L16.5 17L18.5 19L22 15.5L23.5 17M13.1 19.9C12.7 20 12.4 20 12 20C7.6 20 4 16.4 4 12S7.6 4 12 4 20 7.6 20 12C20 12.4 20 12.7 19.9 13.1C20.6 13.2 21.2 13.4 21.8 13.7C21.9 13.1 22 12.6 22 12C22 6.5 17.5 2 12 2S2 6.5 2 12C2 17.5 6.5 22 12 22C12.6 22 13.2 21.9 13.7 21.8C13.4 21.3 13.2 20.6 13.1 19.9M15.6 14.1L12.5 12.3V7H11V13L14.5 15.1C14.8 14.7 15.2 14.4 15.6 14.1Z",
  solar:
    "M3.55 19.09L4.96 20.5L6.76 18.71L5.34 17.29M12 6C8.69 6 6 8.69 6 12S8.69 18 12 18 18 15.31 18 12C18 8.68 15.31 6 12 6M20 13H23V11H20M17.24 18.71L19.04 20.5L20.45 19.09L18.66 17.29M20.45 5L19.04 3.6L17.24 5.39L18.66 6.81M13 1H11V4H13M6.76 5.39L4.96 3.6L3.55 5L5.34 6.81L6.76 5.39M1 13H4V11H1M13 20H11V23H13",
  wind:
    "M4,10A1,1 0 0,1 3,9A1,1 0 0,1 4,8H12A2,2 0 0,0 14,6A2,2 0 0,0 12,4C11.45,4 10.95,4.22 10.59,4.59C10.2,5 9.56,5 9.17,4.59C8.78,4.2 8.78,3.56 9.17,3.17C9.9,2.45 10.9,2 12,2A4,4 0 0,1 16,6A4,4 0 0,1 12,10H4M19,12A1,1 0 0,0 20,11A1,1 0 0,0 19,10C18.72,10 18.47,10.11 18.29,10.29C17.9,10.68 17.27,10.68 16.88,10.29C16.5,9.9 16.5,9.27 16.88,8.88C17.42,8.34 18.17,8 19,8A3,3 0 0,1 22,11A3,3 0 0,1 19,14H5A1,1 0 0,1 4,13A1,1 0 0,1 5,12H19M18,18H4A1,1 0 0,1 3,17A1,1 0 0,1 4,16H18A3,3 0 0,1 21,19A3,3 0 0,1 18,22C17.17,22 16.42,21.66 15.88,21.12C15.5,20.73 15.5,20.1 15.88,19.71C16.27,19.32 16.9,19.32 17.29,19.71C17.47,19.89 17.72,20 18,20A1,1 0 0,0 19,19A1,1 0 0,0 18,18Z",
  cash:
    "M3,6H21V18H3V6M12,9A3,3 0 0,1 15,12A3,3 0 0,1 12,15A3,3 0 0,1 9,12A3,3 0 0,1 12,9M7,8A2,2 0 0,1 5,10V14A2,2 0 0,1 7,16H17A2,2 0 0,1 19,14V10A2,2 0 0,1 17,8H7Z",
  other:
    "M17,8C8,10 5.9,16.17 3.82,21.34L5.71,22L6.66,19.7C7.14,19.87 7.64,20 8,20C19,20 22,3 22,3C21,5 14,5.25 9,6.25C4,7.25 2,11.5 2,13.5C2,15.5 3.75,17.25 3.75,17.25C7,8 17,8 17,8Z",
};

const HOUSE =
  "M40 268Q40 225 72 196L206 75Q256 32 306 75L440 196Q472 225 472 268L472 420Q472 472 420 472L92 472Q40 472 40 420Z";

// ---------- small helpers ----------

const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );

const isNum = (value) => value !== null && value !== "" && !Number.isNaN(Number(value));
const toDate = (value) => {
  if (!value || value === "unknown" || value === "unavailable") return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
};
const HOUR = 3600 * 1000;
const QUARTER = 15 * 60 * 1000;

// The licence of the prices, with "CC BY 4.0" kept on one line when it wraps.
function creditHtml(value) {
  return esc(value).replace(/CC BY 4\.0/g, "CC\u00a0BY\u00a04.0");
}

// Keeps a time range ("09:45-16:45") and a share ("56 %") on one line when the text wraps.
function keepTogether(value) {
  return String(value).replace(/(\d) %/g, "$1\u00a0%").replace(/(\d)-(\d)/g, "$1\u2060-\u2060$2");
}

// Requested once per page; afterwards hass.localize knows the card texts.
let textsRequested = false;
function requestTexts(hass) {
  if (textsRequested || !hass?.loadBackendTranslation) return;
  textsRequested = true;
  hass.loadBackendTranslation("selector", DOMAIN).catch(() => {
    textsRequested = false;
  });
}

function text(hass, key, vars = {}) {
  let value = hass?.localize ? hass.localize(TEXT_PREFIX + key, vars) : "";
  if (!value) {
    value = EN[key] || key;
    for (const [name, replacement] of Object.entries(vars)) {
      value = value.replace(`{${name}}`, replacement);
    }
  }
  return value;
}

function language(hass) {
  return hass?.locale?.language || hass?.language || navigator.language || "en";
}

function timeZone(hass) {
  return hass?.locale?.time_zone === "server" ? hass?.config?.time_zone : undefined;
}

function hour12(hass) {
  const format = hass?.locale?.time_format;
  if (format === "12") return true;
  if (format === "24") return false;
  return undefined;
}

function formatTime(hass, date) {
  return new Intl.DateTimeFormat(language(hass), {
    hour: "2-digit",
    minute: "2-digit",
    hour12: hour12(hass),
    timeZone: timeZone(hass),
  }).format(date);
}

// The wall clock in the display time zone: day key and minutes since midnight.
function wallClock(hass, date) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
      timeZone: timeZone(hass),
    })
      .formatToParts(date)
      .map((part) => [part.type, part.value]),
  );
  return {
    day: `${parts.year}-${parts.month}-${parts.day}`,
    minutes: Number(parts.hour) * 60 + Number(parts.minute),
    seconds: Number(parts.second),
  };
}

function startOfDay(hass, date) {
  const clock = wallClock(hass, date);
  return new Date(date.getTime() - (clock.minutes * 60 + clock.seconds) * 1000 - date.getMilliseconds());
}

function dayOffset(hass, date, now = new Date()) {
  const a = startOfDay(hass, now).getTime();
  const b = startOfDay(hass, date).getTime();
  return Math.round((b - a) / (24 * HOUR));
}

// "09:45", "tomorrow 09:45" or "Sat 09:45".
function formatWhen(hass, date) {
  const offset = dayOffset(hass, date);
  if (offset === 0) return formatTime(hass, date);
  if (offset === 1) return `${text(hass, "tomorrow").toLowerCase()} ${formatTime(hass, date)}`;
  const weekday = new Intl.DateTimeFormat(language(hass), {
    weekday: "short",
    timeZone: timeZone(hass),
  }).format(date);
  return `${weekday} ${formatTime(hass, date)}`;
}

function uses24h(hass) {
  return !/\d\s?[^\d\s:.]/.test(formatTime(hass, new Date(2020, 0, 1, 13, 0)));
}

// An end at midnight reads "24:00" of the day before, not "tomorrow 00:00".
function formatEnd(hass, date) {
  const clock = wallClock(hass, date);
  const uses24 = uses24h(hass);
  if (clock.minutes !== 0 || !uses24) return formatWhen(hass, date);
  const before = new Date(date.getTime() - 60000);
  const offset = dayOffset(hass, before);
  if (offset === 0) return "24:00";
  if (offset === 1) return `${text(hass, "tomorrow").toLowerCase()} 24:00`;
  const weekday = new Intl.DateTimeFormat(language(hass), { weekday: "short", timeZone: timeZone(hass) }).format(before);
  return `${weekday} 24:00`;
}

// "09:45-16:45", "tomorrow 22:00-24:00", "22:00-tomorrow 02:00": the day
// only once, and an end at midnight as 24:00 of the start's day.
function formatRange(hass, start, end, from = formatWhen(hass, start)) {
  if (!end) return from;
  const day = dayOffset(hass, start);
  const midnight = wallClock(hass, end).minutes === 0 && dayOffset(hass, new Date(end.getTime() - 60000)) === day;
  let to;
  if (midnight && uses24h(hass)) to = "24:00";
  else if (dayOffset(hass, end) === day) to = formatTime(hass, end);
  else to = formatEnd(hass, end);
  return `${from}-${to}`;
}

function formatDuration(hass, ms) {
  const minutes = Math.max(0, Math.round(ms / 60000));
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  const lang = language(hass);
  const unit = (value, name) =>
    new Intl.NumberFormat(lang, { style: "unit", unit: name, unitDisplay: "short" }).format(value);
  if (hours && rest) return `${unit(hours, "hour")} ${unit(rest, "minute")}`;
  return hours ? unit(hours, "hour") : unit(rest, "minute");
}

function formatIn(hass, date) {
  const minutes = Math.round((date.getTime() - Date.now()) / 60000);
  const rtf = new Intl.RelativeTimeFormat(language(hass), { numeric: "auto" });
  return Math.abs(minutes) < 90 ? rtf.format(minutes, "minute") : rtf.format(Math.round(minutes / 60), "hour");
}

function formatShare(hass, value) {
  if (!isNum(value)) return "";
  return `${new Intl.NumberFormat(language(hass), { maximumFractionDigits: 0 }).format(Number(value))} %`;
}

// "0,180 €/kWh" or, short, "0,18 €". The currency comes from the unit of
// the price sensor (EUR, or UAH for Ukraine).
function formatPrice(hass, value, currency, short = false) {
  if (!isNum(value)) return "";
  const digits = short ? 2 : 3;
  const options = { minimumFractionDigits: digits, maximumFractionDigits: digits };
  let out;
  try {
    out = new Intl.NumberFormat(language(hass), { ...options, style: "currency", currency }).format(Number(value));
  } catch {
    out = `${new Intl.NumberFormat(language(hass), options).format(Number(value))} ${currency}`;
  }
  return short ? out : `${out}/kWh`;
}

function palette(hass) {
  return hass?.themes?.darkMode ? "dark" : "light";
}

function signalColor(hass, signal) {
  const colors = COLORS[palette(hass)];
  if (signal === "green") return colors.green;
  if (signal === "yellow") return colors.yellow;
  if (signal === "red" || signal === "grid_congestion") return colors.red;
  return "var(--disabled-text-color, #9e9e9e)";
}

function svgIcon(path, color, size = 18) {
  return `<svg class="icon" width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true"><path d="${path}" fill="${color}"/></svg>`;
}

function signalIcon(hass, signal, size = 18) {
  const path = signal === "grid_congestion" ? ICONS.congestion : signal === "green" ? ICONS.green : ICONS.signal;
  return svgIcon(path, signalColor(hass, signal), size);
}

// The brand house with only the bar of the current signal lit.
function houseIcon(hass, signal, size = 22) {
  const off = "var(--disabled-text-color, #bdbdbd)";
  const color = signalColor(hass, signal);
  const lit = (which) => (which === signal || (which === "red" && signal === "grid_congestion") ? color : off);
  return `<svg width="${size}" height="${size}" viewBox="0 0 512 512" aria-hidden="true">
    <path d="${HOUSE}" fill="none" stroke="${color}" stroke-width="44"/>
    <rect x="120" y="356" width="72" height="80" rx="14" fill="${lit("red")}"/>
    <rect x="220" y="292" width="72" height="144" rx="14" fill="${lit("yellow")}"/>
    <rect x="320" y="216" width="72" height="220" rx="14" fill="${lit("green")}"/></svg>`;
}

// ---------- entities of a country ----------

function entitiesOf(hass, deviceId) {
  const found = {};
  if (!hass?.entities || !deviceId) return found;
  for (const [entityId, entry] of Object.entries(hass.entities)) {
    if (entry.platform === DOMAIN && entry.device_id === deviceId && entry.translation_key) {
      found[entry.translation_key] = entityId;
    }
  }
  return found;
}

function firstDevice(hass) {
  if (!hass?.entities) return undefined;
  const entry = Object.values(hass.entities).find(
    (item) => item.platform === DOMAIN && item.translation_key === "share" && item.device_id,
  );
  return entry?.device_id;
}

function countryName(hass, deviceId) {
  const device = hass?.devices?.[deviceId];
  if (!device) return "";
  if (device.name_by_user) return device.name_by_user;
  return String(device.name || "").replace(/^Energy-Charts\s+/, "");
}

// Everything the cards show, read from the entities of one country.
function readCountry(hass, deviceId) {
  const ids = entitiesOf(hass, deviceId);
  const st = (key) => (ids[key] ? hass.states[ids[key]] : undefined);
  const share = st("share");
  const signal = st("signal");
  const available = Boolean(share && signal && share.state !== "unavailable" && signal.state !== "unavailable");
  const attrs = share?.attributes || {};
  const step = (Number(attrs.interval_minutes) || 15) * 60000;
  const raw = Array.isArray(attrs.forecast) ? attrs.forecast : [];
  const forecast = raw
    .map((item) => ({ start: toDate(item.start), share: Number(item.share), signal: item.signal }))
    .filter((item) => item.start && isNum(item.share));
  forecast.forEach((item, index) => {
    const next = forecast[index + 1];
    item.end = next && next.start - item.start <= step ? next.start : new Date(item.start.getTime() + step);
  });
  const forecastEnd = toDate(attrs.forecast_end) || forecast.at(-1)?.end || null;
  const greenNow = st("green_now");
  const greenestNow = st("greenest_now");
  const best24 = st("greenest_24h");
  const bestToday = st("greenest_today");
  const nextGreen = st("next_green");
  const windowEntity = st("greenest_window");
  const priceEntity = st("price");
  const cheap24 = st("cheapest_24h");
  const cheapToday = st("cheapest_today");
  const sourceSeries = (key) => {
    const entity = st(key);
    if (!entity || !Array.isArray(entity.attributes?.forecast)) return null;
    return {
      now: isNum(entity.state) ? Number(entity.state) : null,
      series: entity.attributes.forecast
        .map((item) => ({ start: toDate(item.start), share: isNum(item.share) ? Number(item.share) : null }))
        .filter((item) => item.start),
    };
  };
  const best = (entity) =>
    entity && toDate(entity.state)
      ? {
          time: toDate(entity.state),
          share: entity.attributes.share,
          signal: entity.attributes.signal,
          end: toDate(entity.attributes.end),
          complete: entity.attributes.window_complete === true,
        }
      : null;
  return {
    ids,
    states: [share, signal, greenNow, greenestNow, best24, bestToday, nextGreen, windowEntity, st("solar_share"), st("wind_share"), st("other_share"), priceEntity, cheap24, cheapToday],
    name: countryName(hass, deviceId),
    available,
    shareObj: share,
    signalObj: signal,
    share: available && isNum(share.state) ? Number(share.state) : null,
    signal: available ? signal.state : null,
    step,
    forecast,
    forecastEnd,
    substitute: attrs.substitute === true,
    greenNow: greenNow?.state === "on",
    greenUntil: toDate(greenNow?.attributes?.until),
    greenestNow: greenestNow?.state === "on",
    best: best(best24),
    bestToday: best(bestToday),
    window:
      toDate(windowEntity?.state) && toDate(windowEntity.attributes?.end)
        ? {
            start: toDate(windowEntity.state),
            end: toDate(windowEntity.attributes.end),
            share: windowEntity.attributes.share,
          }
        : null,
    next: toDate(nextGreen?.state)
      ? { start: toDate(nextGreen.state), end: toDate(nextGreen.attributes?.end) }
      : null,
    sources: { solar: sourceSeries("solar_share"), wind: sourceSeries("wind_share"), other: sourceSeries("other_share") },
    price: readPrice(priceEntity, cheap24, cheapToday),
  };
}

// The day-ahead price, when the price option of the entry is on.
function readPrice(entity, cheap24, cheapToday) {
  if (!entity) return null;
  const attrs = entity.attributes || {};
  const currency = String(attrs.unit_of_measurement || "EUR/kWh").split("/")[0] || "EUR";
  const series = (Array.isArray(attrs.forecast) ? attrs.forecast : [])
    .map((item) => ({ start: toDate(item.start), price: isNum(item.price) ? Number(item.price) : null }))
    .filter((item) => item.start && item.price !== null);
  series.forEach((item, index) => {
    const next = series[index + 1];
    const before = series[index - 1];
    const step = before ? item.start - before.start : QUARTER;
    item.end = next && next.start - item.start <= HOUR ? next.start : new Date(item.start.getTime() + Math.min(step, HOUR));
  });
  const cheap = (state) =>
    state && toDate(state.state) && isNum(state.attributes?.price)
      ? { time: toDate(state.state), end: toDate(state.attributes.end), price: Number(state.attributes.price) }
      : null;
  return {
    available: entity.state !== "unavailable" && isNum(entity.state),
    now: isNum(entity.state) ? Number(entity.state) : null,
    currency,
    series,
    cheapest: cheap(cheap24),
    cheapestToday: cheap(cheapToday),
    credit: typeof attrs.attribution === "string" ? attrs.attribution : "",
  };
}

// "Cheapest 05:15 · 0,150 €/kWh" from the cheapest time of the next 24 hours.
function cheapestLine(hass, price, short = false) {
  if (!price?.cheapest) return "";
  return `${text(hass, "cheapest_at", { time: formatWhen(hass, price.cheapest.time) })} · ${formatPrice(hass, price.cheapest.price, price.currency, short)}`;
}

function signalWord(hass, country, value) {
  if (!value) return "";
  if (hass.formatEntityState && country.signalObj) return hass.formatEntityState(country.signalObj, value);
  return value;
}

function unavailableWord(hass) {
  return hass.localize?.("state.default.unavailable") || "Unavailable";
}

// "Green until 16:45", "Next green 09:45-16:45" or, without a green phase,
// "Greenest 13:00, 96 %" with the signal of that time.
function nextLine(hass, country) {
  if (country.greenNow && country.greenUntil) {
    const atEnd = country.forecastEnd && Math.abs(country.greenUntil - country.forecastEnd) < 60000;
    return {
      text: text(hass, atEnd ? "green_until_at_least" : "green_until", { time: formatEnd(hass, country.greenUntil) }),
    };
  }
  if (country.next) {
    return {
      text: text(hass, "next_green", { time: formatRange(hass, country.next.start, country.next.end) }),
      duration: country.next.end ? country.next.end - country.next.start : null,
    };
  }
  if (country.greenestNow) return { text: text(hass, "greenest_now"), dot: country.signal };
  if (country.best) {
    return {
      text: `${text(hass, "greenest_at", { time: formatWhen(hass, country.best.time) })}, ${formatShare(hass, country.best.share)}`,
      dot: country.best.signal,
    };
  }
  return { text: text(hass, "no_green_phase") };
}

// One rule for every card: the label never claims more than the forecast covers.
function bestLabel(hass, country) {
  const best = country.best;
  if (best?.complete) return text(hass, "greenest_24h");
  const end = country.forecastEnd;
  if (!end) return text(hass, "greenest_time");
  const clock = wallClock(hass, end);
  if (clock.minutes === 0 && dayOffset(hass, end) === 1) return text(hass, "greenest_today");
  return text(hass, "greenest_until", { time: formatEnd(hass, end) });
}

// While now is the greenest time: until when, by the rule of "Greenest
// now" (no interval of the next 24 hours has a higher share). Null when the
// forecast does not tell.
function greenestUntil(country) {
  const now = new Date();
  const items = country.forecast.filter((item) => item.end > now);
  for (let index = 0; index < items.length; index += 1) {
    const item = items[index];
    const horizon = item.start.getTime() + 24 * HOUR;
    const ahead = items.filter((other) => other.start > item.start && other.start < horizon);
    if (!ahead.length) return null;
    if (item.share < Math.max(...ahead.map((other) => other.share))) return index === 0 ? null : item.start;
  }
  return null;
}

function dot(hass, signal) {
  return signal ? `<i class="dot" style="background:${signalColor(hass, signal)}"></i>` : "";
}

function chip(hass, country, compact = false) {
  if (!country.available) return `<span class="chip">${esc(unavailableWord(hass))}</span>`;
  const color = signalColor(hass, country.signal);
  const word = compact ? "" : `<b>${esc(signalWord(hass, country, country.signal))}</b>`;
  return `<span class="chip" style="background:color-mix(in srgb, ${color} 18%, transparent)">${signalIcon(hass, country.signal)}${word}<span>${esc(formatShare(hass, country.share))}</span></span>`;
}

// ---------- bar chart (shared by several cards) ----------

// Where a marker label goes so it stays inside the chart: centred over the
// marker where it fits, otherwise against the nearer edge. The label is
// 12 px bold, about 6.6 px per character.
function labelPlace(mx, label, width) {
  const half = (String(label).length * 6.6) / 2;
  if (mx - half < 2) return { x: 2, anchor: "start" };
  if (mx + half > width - 2) return { x: width - 2, anchor: "end" };
  return { x: mx, anchor: "middle" };
}

// Bars from `from` to `to`, placed by time; height is the share, colour the
// signal. Hatched after the end of the forecast.
function barChart(hass, uid, items, opts) {
  const { from, to, width, height, past = [], marker, ticks = [], nowLine = false, forecastEnd, band, price } = opts;
  const span = to - from;
  const x = (date) => ((date - from) / span) * width;
  // Room above the highest bar for the marker and its label.
  const plot = height - 34;
  const top = Math.max(100, ...items.map((item) => item.share), ...past.map((item) => item.share));
  const bar = (item, dim) => {
    const x0 = Math.max(0, x(item.start));
    const x1 = Math.min(width, x(item.end));
    if (x1 <= x0) return "";
    const h = Math.max(2, (plot * Math.max(0, item.share)) / top);
    const gap = x1 - x0 > 3 ? 1 : 0;
    const hatch = item.signal === "grid_congestion" ? ` stroke="var(--primary-text-color)" stroke-width="0.6" stroke-dasharray="2 2"` : "";
    return `<rect x="${(x0 + gap / 2).toFixed(1)}" y="${(height - h).toFixed(1)}" width="${Math.max(0.8, x1 - x0 - gap).toFixed(1)}" height="${h.toFixed(1)}" rx="1" fill="${signalColor(hass, item.signal)}" opacity="${dim ? 0.35 : 1}"${hatch}/>`;
  };
  let out = "";
  // The greenest window as a light band behind the bars, with a line on top.
  if (band && band.end > from && band.start < to) {
    const b0 = Math.max(0, x(band.start));
    const b1 = Math.min(width, x(band.end));
    const green = signalColor(hass, "green");
    out += `<rect x="${b0.toFixed(1)}" y="0" width="${(b1 - b0).toFixed(1)}" height="${height}" rx="3" fill="${green}" opacity="0.14"/>`;
    out += `<rect x="${b0.toFixed(1)}" y="0" width="${(b1 - b0).toFixed(1)}" height="3" rx="1.5" fill="${green}"/>`;
  }
  out += past.map((item) => bar(item, true)).join("") + items.map((item) => bar(item, false)).join("");
  if (forecastEnd && forecastEnd < to) {
    const x0 = Math.max(0, x(forecastEnd));
    out += `<rect x="${x0.toFixed(1)}" y="${(height * 0.3).toFixed(1)}" width="${(width - x0).toFixed(1)}" height="${(height * 0.7).toFixed(1)}" fill="url(#hatch-${uid})"/>`;
    if (width - x0 > 90) {
      out += `<text x="${((x0 + width) / 2).toFixed(1)}" y="${(height * 0.68).toFixed(1)}" class="muted" text-anchor="middle">${esc(text(hass, "no_forecast_yet"))}</text>`;
    }
  }
  if (price) out += priceLine(hass, price, { x, width, height, plot });
  if (marker) {
    // Kept 5 px inside the edges, so the triangle is never cut in half.
    const mx = Math.min(width - 5, Math.max(5, x(marker.start) + (x(marker.end) - x(marker.start)) / 2));
    const my = height - (plot * Math.max(0, marker.share)) / top;
    let { x: lx, anchor } = labelPlace(mx, marker.label, width);
    // Move the label off the dashed now line when they would meet.
    const nx = nowLine ? x(new Date()) : -1000;
    if (anchor === "middle" && Math.abs(mx - nx) < 45) {
      anchor = mx >= nx ? "start" : "end";
      lx = mx >= nx ? nx + 4 : nx - 4;
    }
    out += `<path d="M${(mx - 5).toFixed(1)} ${(my - 10).toFixed(1)} l5 6 l5 -6z" fill="var(--primary-text-color)"/>`;
    out += `<text x="${lx.toFixed(1)}" y="${(my - 14).toFixed(1)}" class="mark" text-anchor="${anchor}">${esc(marker.label)}</text>`;
  }
  if (nowLine) {
    const nx = x(new Date());
    if (nx >= 0 && nx <= width) {
      out += `<line x1="${nx.toFixed(1)}" x2="${nx.toFixed(1)}" y1="2" y2="${height}" stroke="var(--primary-text-color)" stroke-width="1.5" stroke-dasharray="2 3"/>`;
    }
  }
  const axis = ticks
    .map((tick) => {
      const tx = x(tick.at);
      const anchor = tx < 20 ? "start" : tx > width - 20 ? "end" : "middle";
      return `<text x="${tx.toFixed(1)}" y="${height + 14}" class="muted" text-anchor="${anchor}">${esc(tick.label)}</text>`;
    })
    .join("");
  return `<svg width="${width}" height="${height + 18}" role="img" aria-hidden="true">
    <defs><pattern id="hatch-${uid}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="var(--divider-color)" stroke-width="2"/></pattern></defs>
    ${out}<line x1="0" x2="${width}" y1="${height}" y2="${height}" stroke="var(--divider-color)"/>${axis}</svg>`;
}

// The day-ahead price as a step line over the bars, on its own scale (the
// highest price at the top of the bars), with the cheapest time as a dot.
// No scale labels: they would run into the marker of the greenest time; the
// line under the chart gives the prices.
function priceLine(hass, price, { x, width, height, plot }) {
  const items = price.items.filter((item) => x(item.end) > 0 && x(item.start) < width);
  if (!items.length) return "";
  const values = items.map((item) => item.price);
  const lo = Math.min(0, ...values);
  const hi = Math.max(...values);
  const span = hi - lo || 1;
  const y = (value) => height - (plot * (value - lo)) / span;
  const points = items
    .map((item) => {
      const py = y(item.price).toFixed(1);
      return `${Math.max(0, x(item.start)).toFixed(1)},${py} ${Math.min(width, x(item.end)).toFixed(1)},${py}`;
    })
    .join(" ");
  const back = "var(--ha-card-background, var(--card-background-color, #fff))";
  let out = "";
  if (lo < 0) {
    out += `<line x1="0" x2="${width}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}" stroke="var(--primary-text-color)" stroke-width="0.8" stroke-dasharray="3 3" opacity="0.6"/>`;
  }
  out += `<polyline points="${points}" fill="none" stroke="${back}" stroke-width="4" stroke-linejoin="round"/>`;
  out += `<polyline points="${points}" fill="none" stroke="var(--primary-text-color)" stroke-width="1.6" stroke-linejoin="round"/>`;
  const cheap = items.find((item) => price.cheapest && +item.start === +price.cheapest.time);
  if (cheap) {
    const cx = Math.min(width - 4, Math.max(4, (x(cheap.start) + x(cheap.end)) / 2));
    out += `<circle cx="${cx.toFixed(1)}" cy="${y(cheap.price).toFixed(1)}" r="3.5" fill="${back}" stroke="var(--primary-text-color)" stroke-width="1.6"/>`;
  }
  return out;
}

// Prices from `from` to `to` for the chart line, or null without prices.
function priceFor(country, from, to, show = true) {
  if (!show || !country.price?.series.length) return null;
  const items = inWindow(country.price.series, from, to);
  return items.length ? { items, currency: country.price.currency, cheapest: country.price.cheapest } : null;
}

// One line under a chart: the price line, the price now and the cheapest time.
function priceLegend(hass, country, narrow = false) {
  const price = country.price;
  if (!price) return "";
  const now = price.available ? formatPrice(hass, price.now, price.currency) : unavailableWord(hass);
  // Narrow cards name only the time of the cheapest price, so the line fits.
  const cheap = narrow && price.cheapest
    ? text(hass, "cheapest_at", { time: formatWhen(hass, price.cheapest.time) })
    : cheapestLine(hass, price);
  const line = `<svg width="16" height="10" aria-hidden="true"><line x1="0" x2="16" y1="5" y2="5" stroke="var(--primary-text-color)" stroke-width="1.6"/></svg>`;
  return `<div class="pline">${line}<span>${esc(text(hass, "price"))} ${esc(now)}${cheap ? ` · ${esc(cheap)}` : ""}</span></div>`;
}

function hourTicks(hass, from, to, every, firstLabel) {
  const ticks = [];
  const start = new Date(Math.ceil(from.getTime() / HOUR) * HOUR);
  for (let at = start; at <= to; at = new Date(at.getTime() + HOUR)) {
    const clock = wallClock(hass, at);
    if (clock.minutes % (every * 60) === 0 && at - from > 0.6 * every * HOUR && to - at > 0.3 * every * HOUR) {
      ticks.push({ at, label: formatTime(hass, at) });
    }
  }
  if (firstLabel) ticks.unshift({ at: from, label: firstLabel });
  return ticks;
}

function inWindow(items, from, to) {
  return items.filter((item) => item.end > from && item.start < to);
}

function highest(items) {
  return items.reduce((best, item) => (!best || item.share > best.share ? item : best), null);
}

// The interval the greenest sensors name, so that charts and text agree;
// the highest bar only when the sensors name none in this window.
function markedItem(country, items) {
  const now = new Date();
  if (country.greenestNow) {
    const current = items.find((item) => item.start <= now && now < item.end);
    if (current) return current;
  }
  if (country.best) {
    const named = items.find((item) => +item.start === +country.best.time);
    if (named) return named;
  }
  return highest(items);
}

// "Greenest 2 h window: 15:00-17:00 · 80 %", or "Now-14:00" while it runs.
function windowLine(hass, country) {
  const win = country.window;
  if (!win) return "";
  const now = new Date();
  const from = win.start <= now ? text(hass, "now") : formatWhen(hass, win.start);
  const time = `${formatRange(hass, win.start, win.end, from)} · ${formatShare(hass, win.share)}`;
  const line = text(hass, "greenest_window", { duration: formatDuration(hass, win.end - win.start), time });
  return `<div class="win"><i style="background:${signalColor(hass, "green")}"></i>${esc(keepTogether(line))}</div>`;
}

// ---------- base element ----------

const BASE_CSS = `
  /* Fill the grid cell; whatever does not fit is clipped, never drawn over
     the next card. */
  :host { display: block; height: 100%; }
  ha-card { height: 100%; box-sizing: border-box; padding: 12px 16px; display: flex; flex-direction: column; cursor: pointer; overflow: hidden; }
  ha-card:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .name { font-size: 16px; font-weight: 500; color: var(--primary-text-color); }
  .muted, .sub { color: var(--secondary-text-color); }
  .sub { font-size: 12px; }
  svg text { font-family: inherit; font-size: 11px; fill: var(--secondary-text-color); }
  /* Outlined in the card colour, so the price line never runs through it. */
  svg text.mark { font-size: 12px; font-weight: 500; fill: var(--primary-text-color); paint-order: stroke; stroke: var(--ha-card-background, var(--card-background-color, #fff)); stroke-width: 3px; stroke-linejoin: round; }
  /* The outline in the card colour keeps the scale readable on the coloured areas. */
  svg text.halo { paint-order: stroke; stroke: var(--ha-card-background, var(--card-background-color, #fff)); stroke-width: 3px; stroke-linejoin: round; }
  .chip { display: inline-flex; align-items: center; gap: 5px; padding: 2px 8px 2px 6px; border-radius: 12px; font-size: 13px; color: var(--primary-text-color); white-space: nowrap; }
  .chip b { font-weight: 500; }
  .dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 5px; }
  .head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .row { display: flex; align-items: center; gap: 8px; }
  .placeholder { color: var(--secondary-text-color); font-size: 14px; padding: 4px 0; cursor: default; }
  .icon { flex: none; }
  .credit { font-size: 10px; color: var(--secondary-text-color); text-align: right; margin-top: 4px; }
  .pline { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--secondary-text-color); margin-top: 4px; min-width: 0; }
  .pline span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pline svg { flex: none; }
  .content { display: flex; flex-direction: column; flex: 1; min-height: 0; }
  /* A chart slot takes the height the text leaves; the chart is drawn into
     it afterwards at its real size and does not change the slot. */
  .slot { flex: 1 1 0; position: relative; overflow: hidden; }
  .slot > svg { position: absolute; left: 0; top: 0; }
`;

let uidCounter = 0;

class EcsElement extends HTMLElement {
  static defaults = {};

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._uid = `ecs${++uidCounter}`;
    this._signature = "";
    this._size = { width: 0, height: 0 };
  }

  setConfig(config) {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    this._config = { ...this.constructor.defaults, ...config };
    this._signature = "";
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    requestTexts(hass);
    this._update();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    // Times like "in 3 hours" and the now line move without a state change.
    this._timer = setInterval(() => {
      this._signature = "";
      this._update();
    }, 60000);
    // Only the width is measured. Heights come from the grid rows: a height
    // measured from the card itself would grow with every render.
    this._resize = new ResizeObserver((entries) => {
      const box = entries[0].contentRect;
      if (Math.abs(box.width - this._size.width) > 1) {
        this._size = { width: box.width, height: this.rowsHeight() };
        this._signature = "";
        this._update();
      }
    });
    this._resize.observe(this);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._resize?.disconnect();
    this._slotObserver?.disconnect();
  }

  _deviceId() {
    return this._config?.device || firstDevice(this._hass);
  }

  _update() {
    const hass = this._hass;
    if (!hass || !this._config) return;
    const country = readCountry(hass, this._deviceId());
    const signature = [
      this._deviceId(),
      hass.themes?.darkMode,
      language(hass),
      hass.localize?.(TEXT_PREFIX + "now") || "",
      Math.round(this._size.width),
      this.rowsHeight(),
      ...country.states.map((state) => (state ? `${state.state}@${state.last_updated}` : "-")),
    ].join("|");
    if (signature === this._signature) return;
    this._signature = signature;
    this._country = country;
    const body = country.ids.share ? this.render(hass, country) : this.placeholder(hass);
    this.shadowRoot.innerHTML = `<style>${BASE_CSS}${this.constructor.css || ""}</style>${body}`;
    this.observeSlots();
    const target = this.shadowRoot.querySelector("[data-more-info]");
    if (target) {
      const open = () =>
        this.dispatchEvent(
          new CustomEvent("hass-more-info", {
            detail: { entityId: target.dataset.moreInfo },
            bubbles: true,
            composed: true,
          }),
        );
      target.addEventListener("click", open);
      target.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          open();
        }
      });
    }
  }

  placeholder(hass) {
    return `<ha-card><div class="placeholder">${esc(text(hass, "select_country"))}</div></ha-card>`;
  }

  // ha-card that opens the more-info dialog of `key` on tap or Enter.
  card(country, key, inner, label) {
    const entityId = country.ids[key] || country.ids.share;
    return `<ha-card role="button" tabindex="0" aria-label="${esc(label || country.name)}" data-more-info="${esc(entityId)}"><div class="content">${inner}</div></ha-card>`;
  }

  // Draw each chart into its slot once the slot has a real size, and again
  // whenever that size changes. The slot size comes from the card layout,
  // never from the chart, so this cannot feed back.
  observeSlots() {
    this._slotObserver?.disconnect();
    const slots = [...this.shadowRoot.querySelectorAll(".slot")];
    if (!slots.length) return;
    const fill = () => {
      for (const slot of slots) {
        const width = Math.floor(slot.clientWidth);
        const height = Math.floor(slot.clientHeight);
        if (width < 40 || height < 30) continue;
        const size = `${width}x${height}`;
        if (slot.dataset.size === size) continue;
        slot.dataset.size = size;
        slot.innerHTML = this._draw?.[slot.dataset.slot]?.(width, height) || "";
      }
    };
    this._slotObserver = new ResizeObserver(fill);
    for (const slot of slots) this._slotObserver.observe(slot);
    fill();
  }

  // Height of the card in a sections view: its rows from grid_options, or
  // the default rows of the card.
  rowsHeight() {
    // Clamped like Home Assistant does it, to the card's minimum and maximum.
    const grid = this.getGridOptions?.() || {};
    let rows = Number(this._config?.grid_options?.rows) || grid.rows || 1;
    if (grid.min_rows) rows = Math.max(rows, grid.min_rows);
    if (grid.max_rows) rows = Math.min(rows, grid.max_rows);
    return rows * 56 + (rows - 1) * 8;
  }

  width(fallback) {
    return Math.max(120, Math.round((this._size.width || fallback) - 32));
  }

  static getStubConfig(hass) {
    const device = firstDevice(hass);
    return device ? { device } : {};
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "device", required: true, selector: { device: { filter: { integration: DOMAIN } } } },
        ...this.options,
      ],
      computeLabel: (schema, localize) => {
        const key = `editor_${schema.name}`;
        return (localize && localize(TEXT_PREFIX + key)) || EN[key] || schema.name;
      },
    };
  }

  static options = [];
}

// ---------- badges ----------

const BADGE_CSS = `
  :host { display: inline-block; height: auto; }
  .badge { display: inline-flex; align-items: center; gap: 8px; height: var(--ha-badge-size, 36px); min-width: var(--ha-badge-size, 36px); padding: 0 12px 0 10px; box-sizing: border-box; border-radius: var(--ha-badge-border-radius, 18px); background: var(--ha-card-background, var(--card-background-color, #fff)); border: 1px solid var(--ha-card-border-color, var(--divider-color, #e0e0e0)); color: var(--primary-text-color); cursor: pointer; font-family: inherit; }
  .badge:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .lines { display: flex; flex-direction: column; line-height: 1.15; text-align: start; }
  .label { font-size: 10px; color: var(--secondary-text-color); }
  .value { font-size: 12px; font-weight: 500; white-space: nowrap; }
`;

class EcsBadge extends EcsElement {
  static css = BADGE_CSS;

  placeholder(hass) {
    return `<div class="badge"><span class="value">${esc(text(hass, "select_country"))}</span></div>`;
  }

  pill(country, key, icon, label, value) {
    const entityId = country.ids[key] || country.ids.share;
    const lab = label ? `<span class="label">${esc(label)}</span>` : "";
    return `<div class="badge" role="button" tabindex="0" aria-label="${esc([label, value].filter(Boolean).join(", "))}" data-more-info="${esc(entityId)}">${icon}<span class="lines">${lab}<span class="value">${esc(value)}</span></span></div>`;
  }
}

class EcsSignalBadge extends EcsBadge {
  static defaults = { show_name: true, show_share: true };
  static options = [
    { name: "show_name", selector: { boolean: {} } },
    { name: "show_share", selector: { boolean: {} } },
  ];

  render(hass, country) {
    const label = this._config.show_name ? country.name : "";
    if (!country.available) {
      return this.pill(country, "signal", svgIcon(ICONS.signal, "var(--disabled-text-color, #9e9e9e)"), label, unavailableWord(hass));
    }
    const share = this._config.show_share ? ` · ${formatShare(hass, country.share)}` : "";
    return this.pill(country, "signal", signalIcon(hass, country.signal), label, `${signalWord(hass, country, country.signal)}${share}`);
  }
}

class EcsBestTimeBadge extends EcsBadge {
  static defaults = { show_name: false };
  static options = [{ name: "show_name", selector: { boolean: {} } }];

  render(hass, country) {
    const prefix = this._config.show_name && country.name ? `${country.name}: ` : "";
    const grey = "var(--disabled-text-color, #9e9e9e)";
    if (!country.available) {
      return this.pill(country, "greenest_24h", svgIcon(ICONS.clock, grey), `${prefix}${bestLabel(hass, country)}`, unavailableWord(hass));
    }
    if (country.greenestNow) {
      return this.pill(country, "greenest_now", svgIcon(ICONS.clock, signalColor(hass, country.signal)), `${prefix}${text(hass, "greenest_now")}`, formatShare(hass, country.share));
    }
    const best = country.best;
    if (!best) {
      return this.pill(country, "greenest_24h", svgIcon(ICONS.clock, grey), `${prefix}${bestLabel(hass, country)}`, hass.localize?.("state.default.unknown") || "Unknown");
    }
    return this.pill(country, "greenest_24h", svgIcon(ICONS.clock, signalColor(hass, best.signal)), `${prefix}${bestLabel(hass, country)}`, `${formatWhen(hass, best.time)} · ${formatShare(hass, best.share)}`);
  }
}

class EcsPriceBadge extends EcsBadge {
  static defaults = { show_name: false };
  static options = [{ name: "show_name", selector: { boolean: {} } }];

  render(hass, country) {
    const label = this._config.show_name && country.name ? `${country.name}: ${text(hass, "price")}` : text(hass, "price");
    const price = country.price;
    const grey = "var(--disabled-text-color, #9e9e9e)";
    if (!price) {
      const off = hass.localize?.("component.switch.entity_component._.state.off") || "Off";
      return this.pill(country, "share", svgIcon(ICONS.cash, grey), label, off);
    }
    if (!price.available) return this.pill(country, "price", svgIcon(ICONS.cash, grey), label, unavailableWord(hass));
    const cheap = price.cheapest ? ` · ${text(hass, "cheapest_at", { time: formatWhen(hass, price.cheapest.time) })}` : "";
    return this.pill(country, "price", svgIcon(ICONS.cash, "var(--primary-color)"), label, `${formatPrice(hass, price.now, price.currency)}${cheap}`);
  }
}

// ---------- small cards ----------

const TILE_CSS = `
  ha-card { padding: 0 10px; justify-content: center; min-height: 56px; box-sizing: border-box; }
  ha-card.with-strip { padding: 10px; min-height: 120px; }
  .tile { display: flex; gap: 10px; align-items: center; min-width: 0; }
  .tic { width: 36px; height: 36px; border-radius: 50%; display: flex; align-items: center; justify-content: center; flex: none; }
  .t1 { font-size: 14px; font-weight: 500; color: var(--primary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .t1 { line-height: 18px; }
  /* Longer languages need a second line in narrow columns; two lines still fit one grid row. */
  .t2 { font-size: 12px; line-height: 15px; color: var(--secondary-text-color); overflow: hidden; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow-wrap: break-word; }
  .lines { min-width: 0; }
  .strip { margin-top: 8px; }
`;

class EcsTileCard extends EcsElement {
  static css = TILE_CSS;
  static defaults = { show_strip: false, show_price: true };
  static options = [{ name: "show_strip", selector: { boolean: {} } }, { name: "show_price", selector: { boolean: {} } }];

  getCardSize() {
    return this._config?.show_strip ? 2 : 1;
  }

  getGridOptions() {
    const rows = this._config?.show_strip ? 2 : 1;
    return { columns: 6, rows, min_columns: 6, min_rows: rows, max_rows: rows };
  }

  render(hass, country) {
    if (!country.available) {
      const inner = `<div class="tile"><span class="tic" style="background:color-mix(in srgb, var(--disabled-text-color, #9e9e9e) 20%, transparent)">${houseIcon(hass, null)}</span><div class="lines"><div class="t1">${esc(unavailableWord(hass))}</div><div class="t2">${esc(country.name)}</div></div></div>`;
      return this.card(country, "share", inner);
    }
    const color = signalColor(hass, country.signal);
    const line = nextLine(hass, country);
    // Only in a wide tile: in a narrow one the price would push out the
    // next green phase, which is what the tile is for.
    const wide = (this._size.width || 0) >= 300;
    const price = this._config.show_price && wide && country.price?.available
      ? `${formatPrice(hass, country.price.now, country.price.currency)} · `
      : "";
    let inner = `<div class="tile"><span class="tic" style="background:color-mix(in srgb, ${color} 20%, transparent)">${houseIcon(hass, country.signal)}</span><div class="lines"><div class="t1">${esc(signalWord(hass, country, country.signal))} · ${esc(formatShare(hass, country.share))}</div><div class="t2">${esc(price)}${dot(hass, line.dot)}${esc(keepTogether(line.text))}</div></div></div>`;
    if (this._config.show_strip) inner += this.strip(hass, country);
    const html = this.card(country, "share", inner, `${country.name}, ${signalWord(hass, country, country.signal)}, ${line.text}`);
    return this._config.show_strip ? html.replace("<ha-card ", '<ha-card class="with-strip" ') : html;
  }

  strip(hass, country) {
    const from = new Date();
    // End on a quarter hour so the label shows a round time like 05:00.
    const to = new Date(Math.floor((from.getTime() + 12 * HOUR) / QUARTER) * QUARTER);
    const width = this.width(240) + 12;
    const x = (date) => ((date - from) / (to - from)) * width;
    const items = inWindow(country.forecast, from, to);
    let rects = items
      .map((item) => {
        const x0 = Math.max(0, x(item.start));
        const x1 = Math.min(width, x(item.end));
        return `<rect x="${x0.toFixed(1)}" y="0" width="${Math.max(0.5, x1 - x0 + 0.4).toFixed(1)}" height="12" fill="${signalColor(hass, item.signal)}"/>`;
      })
      .join("");
    if (country.forecastEnd && country.forecastEnd < to) {
      const x0 = Math.max(0, x(country.forecastEnd));
      rects += `<rect x="${x0.toFixed(1)}" y="0" width="${(width - x0).toFixed(1)}" height="12" fill="url(#hatch-${this._uid})"/>`;
    }
    const best = markedItem(country, items);
    const mx = best ? Math.min(width - 4, Math.max(4, x(best.start) + (x(best.end) - x(best.start)) / 2)) : 0;
    const mark = best ? `<path d="M${(mx - 4).toFixed(1)} 0 l4 5 l4 -5z" fill="var(--primary-text-color)"/>` : "";
    return `<svg class="strip" width="${width}" height="42" aria-hidden="true">
      <defs><clipPath id="clip-${this._uid}"><rect width="${width}" height="12" rx="4"/></clipPath>
      <pattern id="hatch-${this._uid}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="var(--divider-color)" stroke-width="2"/></pattern></defs>
      <g clip-path="url(#clip-${this._uid})" transform="translate(0 7)">${rects}</g>${mark}
      <text x="0" y="36">${esc(text(hass, "now"))}</text><text x="${width}" y="36" text-anchor="end">${esc(formatTime(hass, to))}</text></svg>`;
  }
}

const BEST_CSS = `
  .big { display: flex; justify-content: space-between; align-items: baseline; margin-top: 4px; color: var(--primary-text-color); white-space: nowrap; }
  .big .time { font-size: 30px; font-weight: 500; line-height: 1.1; }
  .big .pct { font-size: 22px; }
  .meta { display: flex; justify-content: space-between; gap: 8px; font-size: 12px; color: var(--secondary-text-color); margin-top: 2px; }
  .meta span:first-child { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meta span:last-child { flex: none; white-space: nowrap; }
  /* Never shrunk: in two rows it may run into the bottom padding, not be cut. */
  .foot { flex: none; font-size: 12px; color: var(--secondary-text-color); border-top: 1px solid var(--divider-color); margin-top: auto; padding-top: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .foot.two { display: flex; justify-content: space-between; gap: 8px; }
  .foot.two span { overflow: hidden; text-overflow: ellipsis; }
  .foot.two span:last-child { flex: none; }
`;

class EcsBestTimeCard extends EcsElement {
  static css = BEST_CSS;
  static defaults = { show_price: true };
  static options = [{ name: "show_price", selector: { boolean: {} } }];

  getCardSize() {
    return 2;
  }

  getGridOptions() {
    return { columns: 6, rows: 2, min_columns: 6, min_rows: 2, max_rows: 3 };
  }

  // The cheapest time for the bottom line, as long as the width allows:
  // with the share now and the price, the time and price, or only the time
  // behind a price icon.
  cheapFoot(hass, country, nowText = "") {
    const width = this._size.width || 0;
    const cheapest = country.price.cheapest;
    if (width >= 300) {
      const line = esc(cheapestLine(hass, country.price, true));
      return nowText ? `<span>${esc(nowText)}</span><span>${line}</span>` : line;
    }
    if (width >= 240) return esc(text(hass, "cheapest_at", { time: formatWhen(hass, cheapest.time) }));
    const icon = svgIcon(ICONS.cash, "var(--secondary-text-color)", 14).replace("<svg ", '<svg style="vertical-align:-3px;margin-right:4px" ');
    return `${icon}${esc(formatWhen(hass, cheapest.time))}`;
  }

  render(hass, country) {
    // A narrow card gets the short title: a second title line would push
    // the bottom line out of the card.
    const narrowTitle = (this._size.width || 0) > 0 && this._size.width < 300;
    const title = country.greenestNow
      ? text(hass, "greenest_now")
      : narrowTitle
        ? text(hass, "greenest_time")
        : bestLabel(hass, country);
    const head = `<div class="sub">${esc(title)}</div>`;
    if (!country.available || (!country.best && !country.greenestNow)) {
      const word = country.available ? hass.localize?.("state.default.unknown") || "Unknown" : unavailableWord(hass);
      return this.card(country, "greenest_24h", `${head}<div class="big"><span class="time">--:--</span></div><div class="meta"><span>${esc(word)}</span></div>`);
    }
    // With the price the cheapest time joins the line of the share now; in
    // a narrow card it takes the line alone.
    const cheapest = this._config.show_price ? country.price?.cheapest : null;
    const nowText = `${text(hass, "now")} ${formatShare(hass, country.share)} · ${signalWord(hass, country, country.signal)}`;
    const wide = (this._size.width || 0) >= 300;
    let nowLine = `<div class="foot">${esc(nowText)}</div>`;
    if (cheapest) nowLine = `<div class="foot${wide ? " two" : ""}">${this.cheapFoot(hass, country, nowText)}</div>`;
    if (country.greenestNow) {
      // Not "Greenest now" a third time: the title says it, this line only
      // until when ("until 22:30"), short enough for narrow cards.
      const until = greenestUntil(country);
      const line = until
        ? text(hass, "until", { time: formatEnd(hass, until) })
        : country.greenNow
          ? nextLine(hass, country).text
          : "";
      const foot = cheapest ? `<div class="foot">${this.cheapFoot(hass, country)}</div>` : "";
      const inner = `${head}<div class="big"><span class="time">${esc(text(hass, "now"))}</span><span class="pct">${esc(formatShare(hass, country.share))}</span></div><div class="meta"><span>${esc(line)}</span><span>${dot(hass, country.signal)}${esc(signalWord(hass, country, country.signal))}</span></div>${foot}`;
      return this.card(country, "greenest_now", inner);
    }
    const best = country.best;
    // The big line shows only the time; "tomorrow" goes into the small line.
    const day = dayOffset(hass, best.time) === 0 ? "" : `${formatWhen(hass, best.time).replace(formatTime(hass, best.time), "").trim()}, `;
    const inner = `${head}<div class="big"><span class="time">${esc(formatTime(hass, best.time))}</span><span class="pct">${esc(formatShare(hass, best.share))}</span></div><div class="meta"><span>${esc(day + formatIn(hass, best.time))}</span><span>${dot(hass, best.signal)}${esc(signalWord(hass, country, best.signal))}</span></div>${nowLine}`;
    return this.card(country, "greenest_24h", inner, `${bestLabel(hass, country)} ${formatWhen(hass, best.time)}`);
  }
}

// ---------- medium cards ----------

const BARS_CSS = `
  .right { font-size: 12px; color: var(--secondary-text-color); text-align: end; }
  .chart { margin-top: 8px; flex: 1; min-height: 0; }
`;

class EcsBarsCard extends EcsElement {
  static css = BARS_CSS;
  static defaults = { hours: 12, show_price: true };
  static options = [{ name: "hours", selector: { select: { options: ["12", "24"], mode: "dropdown" } } }, { name: "show_price", selector: { boolean: {} } }];

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, rows: 4, min_columns: 6, min_rows: 4, max_rows: 6 };
  }

  render(hass, country) {
    const narrow = (this._size.width || 480) < 360;
    const line = nextLine(hass, country);
    const right = line.duration
      ? `${esc(line.text.split("-")[0])}<br>${esc(text(hass, "next_green_for", { duration: formatDuration(hass, line.duration) }))}`
      : `${dot(hass, line.dot)}${esc(line.text)}`;
    // Narrow: the next green phase goes under the name, not beside it,
    // where it would wrap into a column of single words.
    const head = narrow
      ? `<div class="head"><div class="row"><span class="name">${esc(country.name)}</span>${chip(hass, country, narrow)}</div></div><div class="sub">${dot(hass, line.dot)}${esc(keepTogether(line.text))}</div>`
      : `<div class="head"><div class="row"><span class="name">${esc(country.name)}</span>${chip(hass, country, narrow)}</div><div class="right">${right}</div></div>`;
    const hours = Number(this._config.hours) === 24 ? 24 : 12;
    const from = new Date();
    const to = new Date(from.getTime() + hours * HOUR);
    const items = inWindow(country.forecast, from, to);
    const best = markedItem(country, items);
    this._draw = {
      chart: (width, height) =>
        barChart(hass, this._uid, items, {
          from,
          to,
          width,
          height: height - 18,
          marker: best && { ...best, label: `${formatWhen(hass, best.start)} · ${formatShare(hass, best.share)}` },
          ticks: hourTicks(hass, from, to, narrow ? hours / 3 : hours / 4, text(hass, "now")),
          forecastEnd: country.forecastEnd,
          band: country.window,
          price: priceFor(country, from, to, this._config.show_price),
        }),
    };
    // The legend needs the room of four rows; below that the chart keeps it.
    const roomy = this.rowsHeight() >= 4 * 56 + 3 * 8 && (this._size.width || 480) >= 300;
    const legend = this._config.show_price && roomy ? priceLegend(hass, country, (this._size.width || 480) < 480) : "";
    return this.card(country, "share", `${head}<div class="slot" data-slot="chart" style="margin-top:8px;min-height:120px"></div>${legend}`);
  }
}

const PHASES_CSS = `
  .list { border-top: 1px solid var(--divider-color); margin-top: 8px; padding-top: 6px; display: grid; grid-template-columns: 6px minmax(0, max-content) minmax(max-content, 1fr) max-content auto; gap: 12px 10px; align-items: center; font-size: 13px; color: var(--primary-text-color); }
  .list.narrow { grid-template-columns: 6px minmax(0, 1fr) auto; font-size: 12px; }
  .ph { display: contents; }
  .ph i { width: 6px; height: 20px; border-radius: 3px; display: block; }
  .ph .range { color: var(--secondary-text-color); }
  .tag { font-size: 11px; border: 1px solid var(--divider-color); border-radius: 10px; padding: 1px 7px; white-space: nowrap; }
  .foot { font-size: 12px; color: var(--secondary-text-color); text-align: end; margin-top: auto; }
  .win { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--primary-text-color); border-top: 1px solid var(--divider-color); margin-top: 10px; padding-top: 8px; }
  .win i { width: 14px; height: 10px; border-radius: 3px; opacity: 0.5; flex: none; }
`;

class EcsPhasesCard extends EcsElement {
  static css = PHASES_CSS;
  static defaults = { max_phases: 4 };
  static options = [{ name: "max_phases", selector: { number: { min: 2, max: 10, mode: "box" } } }];

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, rows: 4, min_columns: 6, min_rows: 3, max_rows: 8 };
  }

  render(hass, country) {
    const narrow = (this._size.width || 480) < 380;
    // Narrow: the chip without the signal word, as in the share bars.
    const head = `<div class="head"><span class="name">${esc(country.name)}</span>${chip(hass, country, narrow)}</div>`;
    const now = new Date();
    const items = country.forecast.filter((item) => item.end > now);
    const phases = [];
    for (const item of items) {
      const last = phases.at(-1);
      if (last && last.signal === item.signal && +last.end === +item.start) {
        last.end = item.end;
        last.min = Math.min(last.min, item.share);
        last.max = Math.max(last.max, item.share);
      } else {
        phases.push({ start: item.start, end: item.end, signal: item.signal, min: item.share, max: item.share });
      }
    }
    const marked = markedItem(country, items);
    const bestAt = marked ? marked.start : null;
    // No more rows than the card's height holds, so none is cut in half:
    // padding and head take about 57 px, the window line 38 (62 when it
    // wraps in a narrow card), a row 32 (40 when narrow rows wrap).
    const room = this.rowsHeight() - 57 - (country.window ? (narrow ? 62 : 38) : 0) - 20;
    const fit = Math.max(1, Math.floor((room + 12) / (narrow ? 40 : 32)));
    const limit = Math.min(fit, Math.max(1, Number(this._config.max_phases) || 4));
    const rows = phases.slice(0, limit).map((phase, index) => {
      const from = index === 0 ? text(hass, "now") : formatWhen(hass, phase.start);
      const sameDay = dayOffset(hass, phase.start) === dayOffset(hass, phase.end) && index > 0;
      const to = sameDay && wallClock(hass, phase.end).minutes !== 0 ? formatTime(hass, phase.end) : formatEnd(hass, phase.end);
      const best = bestAt && phase.start <= bestAt && bestAt < phase.end;
      const word = esc(signalWord(hass, country, phase.signal));
      if (narrow) {
        return `<div class="ph"><i style="background:${signalColor(hass, phase.signal)}"></i><span>${esc(from)} - ${esc(to)}</span><span>${word}${best ? " ★" : ""}</span></div>`;
      }
      const low = formatShare(hass, phase.min);
      const high = formatShare(hass, phase.max);
      const range = low === high ? high : `${low.replace(" %", "")}-${high}`;
      const tagText = country.greenestNow && index === 0 ? text(hass, "greenest_now") : text(hass, "greenest_at", { time: formatTime(hass, bestAt) });
      const tag = best ? `<span class="tag">${esc(tagText)}</span>` : "<span></span>";
      return `<div class="ph"><i style="background:${signalColor(hass, phase.signal)}"></i><span>${esc(from)} - ${esc(to)}</span><span>${word}</span><span class="range">${esc(range)}</span>${tag}</div>`;
    });
    // The last row already shows where the forecast ends when it reaches it.
    const shown = phases.slice(0, limit);
    const reachesEnd = shown.length && country.forecastEnd && +shown.at(-1).end >= +country.forecastEnd;
    // Narrow cards leave "Forecast until" out: it would wrap and be cut.
    const foot = country.forecastEnd && !reachesEnd && !narrow
      ? `<div class="foot">${esc(text(hass, "forecast_until", { time: formatEnd(hass, country.forecastEnd) }))}</div>`
      : "";
    return this.card(country, "share", `${head}<div class="list${narrow ? " narrow" : ""}">${rows.join("")}</div>${windowLine(hass, country)}${foot}`);
  }
}

// ---------- large cards ----------

const LARGE_CSS = `
  .lane { font-size: 12px; color: var(--secondary-text-color); margin-top: 8px; }
  .facts { display: flex; justify-content: space-between; gap: 8px; border-top: 1px solid var(--divider-color); padding-top: 8px; margin-top: auto; }
  .facts .k { font-size: 11px; color: var(--secondary-text-color); }
  .facts .v { font-size: 14px; color: var(--primary-text-color); }
  .legend { display: flex; flex-wrap: wrap; gap: 12px; margin: 8px 0 6px; font-size: 12px; color: var(--primary-text-color); }
  .legend span { display: inline-flex; gap: 4px; align-items: center; }
  .empty { height: 28px; border: 1px dashed var(--divider-color); border-radius: 6px; display: flex; align-items: center; justify-content: center; font-size: 12px; color: var(--secondary-text-color); }
`;

function facts(hass, country) {
  const cell = (key, value, note = "") =>
    `<div><div class="k">${esc(key)}</div><div class="v">${esc(keepTogether(value))}</div><div class="k">${esc(note)}</div></div>`;
  let first;
  if (country.greenNow && country.greenUntil) {
    first = cell(text(hass, "next_green_phase"), text(hass, "green_until", { time: formatEnd(hass, country.greenUntil) }));
  } else if (country.next) {
    const note = country.next.end ? formatDuration(hass, country.next.end - country.next.start) : "";
    first = cell(text(hass, "next_green_phase"), formatRange(hass, country.next.start, country.next.end), note);
  } else {
    first = cell(text(hass, "next_green_phase"), text(hass, "no_green_phase"));
  }
  const best = country.greenestNow
    ? cell(text(hass, "greenest_time"), text(hass, "greenest_now"))
    : country.best
      ? cell(bestLabel(hass, country), `${formatWhen(hass, country.best.time)} · ${formatShare(hass, country.best.share)}`)
      : cell(text(hass, "greenest_time"), "-");
  // The attribute's own translated name ("Forecast until", "Prognose bis").
  const endLabel =
    (country.shareObj && hass.formatEntityAttributeName?.(country.shareObj, "forecast_end")) ||
    text(hass, "forecast_until", { time: "" }).trim();
  const end = country.forecastEnd ? cell(endLabel, formatEnd(hass, country.forecastEnd)) : "";
  return `<div class="facts">${first}${best}${end}</div>`;
}

// History of the share and the signal since midnight, for the dimmed past
// of the two-day chart. Fetched at most every 15 minutes.
const historyCache = new Map();

async function pastIntervals(hass, country) {
  const ids = [country.ids.share, country.ids.signal];
  if (!ids[0] || !ids[1] || !hass.callWS) return [];
  const now = new Date();
  const from = startOfDay(hass, now);
  const key = `${ids.join(",")}|${from.toISOString()}`;
  const cached = historyCache.get(key);
  if (cached && now - cached.at < 15 * 60000) return cached.items;
  let result;
  try {
    result = await hass.callWS({
      type: "history/history_during_period",
      start_time: from.toISOString(),
      end_time: now.toISOString(),
      entity_ids: ids,
      minimal_response: true,
      no_attributes: true,
      significant_changes_only: false,
    });
  } catch (err) {
    return cached?.items || [];
  }
  const series = (entityId) =>
    (result?.[entityId] || [])
      .map((row) => ({ at: new Date(1000 * (row.lu ?? row.lc ?? 0)), value: row.s }))
      .filter((row) => row.at.getTime() > 0);
  const shares = series(ids[0]);
  const signals = series(ids[1]);
  const valueAt = (rows, at) => {
    let found;
    for (const row of rows) {
      if (row.at <= at) found = row.value;
      else break;
    }
    return found;
  };
  const items = [];
  for (let start = from; start < now; start = new Date(start.getTime() + country.step)) {
    const end = new Date(start.getTime() + country.step);
    const probe = new Date(Math.min(end.getTime(), now.getTime()) - 1000);
    const share = valueAt(shares, probe);
    const signal = valueAt(signals, probe);
    if (isNum(share) && signal && signal !== "unavailable" && signal !== "unknown") {
      items.push({ start, end, share: Number(share), signal });
    }
  }
  historyCache.set(key, { at: now, items });
  return items;
}

class EcsTwoDayCard extends EcsElement {
  static css = LARGE_CSS;
  static defaults = { show_price: true };
  static options = [{ name: "show_price", selector: { boolean: {} } }];

  getCardSize() {
    return 7;
  }

  getGridOptions() {
    // Full width at least: narrower, the facts wrap and push the credit out.
    return { columns: 12, rows: 7, min_columns: 12, min_rows: 7, max_rows: 9 };
  }

  render(hass, country) {
    const line = nextLine(hass, country);
    const head = `<div class="head"><span class="name">${esc(country.name)}</span>${chip(hass, country)}</div><div class="sub">${dot(hass, line.dot)}${esc(line.text)}</div>`;
    const now = new Date();
    const today = startOfDay(hass, now);
    const tomorrow = startOfDay(hass, new Date(today.getTime() + 26 * HOUR));
    const after = startOfDay(hass, new Date(tomorrow.getTime() + 26 * HOUR));
    const ticks = (from, to) => {
      const list = hourTicks(hass, from, to, 6);
      list.unshift({ at: from, label: formatTime(hass, from) });
      list.push({ at: to, label: formatTime(hass, to) === formatTime(hass, from) ? "24:00" : formatTime(hass, to) });
      return list;
    };
    const ahead = inWindow(country.forecast, now, tomorrow).filter((item) => item.end > now);
    const bestToday = markedItem(country, ahead);
    const past = (this._past || []).filter((item) => item.start >= today && item.end <= now);
    const todayItems = inWindow(country.forecast, today, tomorrow);
    const drawToday = (width, height) => barChart(hass, `${this._uid}a`, todayItems, {
      from: today,
      to: tomorrow,
      width,
      height: height - 18,
      past,
      nowLine: true,
      marker: bestToday && { ...bestToday, label: `${formatTime(hass, bestToday.start)} · ${formatShare(hass, bestToday.share)}` },
      ticks: ticks(today, tomorrow),
      forecastEnd: country.forecastEnd,
      band: country.window,
      price: priceFor(country, today, tomorrow, this._config.show_price),
    });
    const next = inWindow(country.forecast, tomorrow, after);
    let tomorrowChart;
    let drawTomorrow = null;
    if (next.length) {
      const bestTomorrow = highest(next);
      tomorrowChart = `<div class="slot" data-slot="tomorrow" style="min-height:90px"></div>`;
      drawTomorrow = (width, height) => barChart(hass, `${this._uid}b`, next, {
        from: tomorrow,
        to: after,
        width,
        height: height - 18,
        marker: bestTomorrow && { ...bestTomorrow, label: `${formatTime(hass, bestTomorrow.start)} · ${formatShare(hass, bestTomorrow.share)}` },
        ticks: ticks(tomorrow, after),
        forecastEnd: country.forecastEnd,
        band: country.window,
        price: priceFor(country, tomorrow, after, this._config.show_price),
      });
    } else {
      tomorrowChart = `<div class="empty">${esc(text(hass, "no_forecast_yet"))}</div>`;
    }
    // Load the past once and draw again when it has arrived.
    if (!this._pastLoading) {
      this._pastLoading = true;
      pastIntervals(hass, country).then((items) => {
        const changed = items.length !== (this._past || []).length;
        this._past = items;
        this._pastLoading = false;
        if (changed) {
          this._signature = "";
          this._update();
        }
      });
    }
    this._draw = { today: drawToday, tomorrow: drawTomorrow };
    const todayChart = `<div class="slot" data-slot="today" style="min-height:100px"></div>`;
    const withPrice = this._config.show_price && country.price;
    // Below the default seven rows the legend would push the facts out.
    const legend = withPrice && this.rowsHeight() >= 7 * 56 + 6 * 8 ? priceLegend(hass, country, (this._size.width || 480) < 480) : "";
    // The licence of the prices only where the card has room for it; the
    // price sensors carry it as well.
    const roomy = (this._size.width || 480) >= 480;
    const credit = withPrice && roomy && country.price.credit ? `<div class="credit">${creditHtml(country.price.credit)}</div>` : "";
    const inner = `${head}<div class="lane">${esc(text(hass, "today"))}</div>${todayChart}<div class="lane">${esc(text(hass, "tomorrow"))}</div>${tomorrowChart}${legend}${facts(hass, country)}<div class="credit">${esc(text(hass, "data_credit"))}</div>${credit}`;
    return this.card(country, "share", inner);
  }
}

class EcsSourcesCard extends EcsElement {
  static css = LARGE_CSS;

  getCardSize() {
    return 7;
  }

  getGridOptions() {
    return { columns: 12, rows: 7, min_columns: 9, min_rows: 6, max_rows: 9 };
  }

  render(hass, country) {
    const colors = SOURCE_COLORS[palette(hass)];
    const head = `<div class="head"><span class="name">${esc(country.name)}</span>${chip(hass, country)}</div>`;
    const layers = ["other", "wind", "solar"].filter((key) => country.sources[key]);
    const legend = `<div class="legend">${["solar", "wind", "other"]
      .filter((key) => country.sources[key])
      .map(
        (key) =>
          `<span>${svgIcon(ICONS[key], colors[key], 16)}${esc(text(hass, key))} <b>${esc(formatShare(hass, country.sources[key].now))}</b></span>`,
      )
      .join("")}<span class="muted"><svg width="16" height="10" aria-hidden="true"><line x1="0" x2="16" y1="5" y2="5" stroke="var(--primary-text-color)" stroke-width="1.6"/></svg>${esc(text(hass, "renewable_share"))}</span></div>`;
    const from = new Date();
    const to = new Date(from.getTime() + 24 * HOUR);
    // Drawn into its slot at the slot's size; the time axis takes 34 px.
    this._draw = {
      chart: (width, slotHeight) => {
        const height = slotHeight - 34;
        const x = (date) => ((date - from) / (to - from)) * width;
        const items = inWindow(country.forecast, from, to);
        const top = Math.max(100, ...items.map((item) => item.share));
        const y = (value) => height - (height * Math.min(value, top)) / top;
        // One column per forecast interval; each layer stacked on the ones below.
        const valueAt = (series, start) => series.find((point) => +point.start === +start)?.share;
        const columns = items.map((item) => {
          let base = 0;
          const stack = {};
          for (const key of layers) {
            const value = valueAt(country.sources[key].series, item.start);
            stack[key] = { from: base, to: base + (isNum(value) ? Math.max(0, value) : 0) };
            base = stack[key].to;
          }
          return { item, stack };
        });
        let areas = "";
        for (const key of layers) {
          const topLine = columns.map((col) => `${x(col.item.start).toFixed(1)},${y(col.stack[key].to).toFixed(1)} ${x(col.item.end).toFixed(1)},${y(col.stack[key].to).toFixed(1)}`);
          const bottomLine = columns
            .slice()
            .reverse()
            .map((col) => `${x(col.item.end).toFixed(1)},${y(col.stack[key].from).toFixed(1)} ${x(col.item.start).toFixed(1)},${y(col.stack[key].from).toFixed(1)}`);
          if (topLine.length) areas += `<polygon points="${topLine.join(" ")} ${bottomLine.join(" ")}" fill="${colors[key]}" opacity="0.85"/>`;
        }
        const shareLine = items.map((item) => `${x(item.start).toFixed(1)},${y(item.share).toFixed(1)} ${x(item.end).toFixed(1)},${y(item.share).toFixed(1)}`).join(" ");
        const strip = items
          .map((item) => `<rect x="${x(item.start).toFixed(1)}" y="${height + 6}" width="${Math.max(0.5, x(item.end) - x(item.start) + 0.4).toFixed(1)}" height="8" fill="${signalColor(hass, item.signal)}"/>`)
          .join("");
        const grid = [25, 50, 75, 100]
          .map((value) => `<line x1="0" x2="${width}" y1="${y(value).toFixed(1)}" y2="${y(value).toFixed(1)}" stroke="var(--divider-color)"/>`)
          .join("");
        const labels = [25, 50, 75].map((value) => `<text class="halo" x="${width - 2}" y="${(y(value) - 3).toFixed(1)}" text-anchor="end">${value} %</text>`).join("");
        let hatch = "";
        if (country.forecastEnd && country.forecastEnd < to) {
          const x0 = Math.max(0, x(country.forecastEnd));
          hatch = `<rect x="${x0.toFixed(1)}" y="${(height * 0.3).toFixed(1)}" width="${(width - x0).toFixed(1)}" height="${(height * 0.7).toFixed(1)}" fill="url(#hatch-${this._uid})"/>`;
        }
        const ticks = hourTicks(hass, from, to, 6, text(hass, "now"))
          .map((tick) => {
            const tx = x(tick.at);
            return `<text x="${tx.toFixed(1)}" y="${height + 30}" text-anchor="${tx < 20 ? "start" : tx > width - 20 ? "end" : "middle"}">${esc(tick.label)}</text>`;
          })
          .join("");
        const svg = `<svg width="${width}" height="${height + 34}" aria-hidden="true">
          <defs><pattern id="hatch-${this._uid}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="var(--divider-color)" stroke-width="2"/></pattern></defs>
          ${grid}${areas}<polyline points="${shareLine}" fill="none" stroke="var(--primary-text-color)" stroke-width="1.6"/>${labels}${hatch}${strip}${ticks}</svg>`;
        return svg;
      },
    };
    return this.card(country, "share", `${head}${legend}<div class="slot" data-slot="chart" style="min-height:160px"></div>${facts(hass, country)}`);
  }
}

// ---------- price card ----------

// Day-ahead prices as bars from `from` to `to`: height is the price, colour
// the signal of that time, so green and cheap show together. Grey where the
// signal forecast has ended. The cheapest time is marked.
function priceChart(hass, uid, country, opts) {
  const { from, to, width, height, ticks = [], band } = opts;
  const price = country.price;
  const items = inWindow(price.series, from, to);
  if (!items.length) {
    return `<svg width="${width}" height="${height + 18}" role="img" aria-hidden="true"><text x="${(width / 2).toFixed(1)}" y="${(height / 2).toFixed(1)}" class="muted" text-anchor="middle">${esc(text(hass, "no_forecast_yet"))}</text><line x1="0" x2="${width}" y1="${height}" y2="${height}" stroke="var(--divider-color)"/></svg>`;
  }
  const x = (date) => ((date - from) / (to - from)) * width;
  const values = items.map((item) => item.price);
  const lo = Math.min(0, ...values);
  const hi = Math.max(0.001, ...values);
  // Room above the highest bar for the marker and its label.
  const plot = height - 34;
  const y = (value) => height - (plot * (value - lo)) / (hi - lo);
  const y0 = y(0);
  const signalAt = (date) => country.forecast.find((item) => item.start <= date && date < item.end)?.signal;
  let out = "";
  if (band && band.end > from && band.start < to) {
    const b0 = Math.max(0, x(band.start));
    const b1 = Math.min(width, x(band.end));
    const green = signalColor(hass, "green");
    out += `<rect x="${b0.toFixed(1)}" y="0" width="${(b1 - b0).toFixed(1)}" height="${height}" rx="3" fill="${green}" opacity="0.14"/>`;
    out += `<rect x="${b0.toFixed(1)}" y="0" width="${(b1 - b0).toFixed(1)}" height="3" rx="1.5" fill="${green}"/>`;
  }
  for (const item of items) {
    const x0 = Math.max(0, x(item.start));
    const x1 = Math.min(width, x(item.end));
    if (x1 <= x0) continue;
    const gap = x1 - x0 > 3 ? 1 : 0;
    const top = Math.min(y(item.price), y0);
    const h = Math.max(1.5, Math.abs(y(item.price) - y0));
    out += `<rect x="${(x0 + gap / 2).toFixed(1)}" y="${top.toFixed(1)}" width="${Math.max(0.8, x1 - x0 - gap).toFixed(1)}" height="${h.toFixed(1)}" rx="1" fill="${signalColor(hass, signalAt(item.start))}"/>`;
  }
  const cheap = items.find((item) => price.cheapest && +item.start === +price.cheapest.time) ||
    items.filter((item) => item.end > new Date()).reduce((best, item) => (!best || item.price < best.price ? item : best), null);
  const mx = cheap ? Math.min(width - 5, Math.max(5, (x(cheap.start) + x(cheap.end)) / 2)) : -1000;
  const last = items.at(-1)?.end;
  if (last && last < to) {
    const x0 = Math.max(0, x(last));
    out += `<rect x="${x0.toFixed(1)}" y="${(height * 0.3).toFixed(1)}" width="${(width - x0).toFixed(1)}" height="${(height * 0.7).toFixed(1)}" fill="url(#hatch-${uid})"/>`;
    // The text only where it does not meet the label of the cheapest time.
    const tx = (x0 + width) / 2;
    if (width - x0 > 90 && Math.abs(tx - mx) > 110) {
      out += `<text x="${tx.toFixed(1)}" y="${(height * 0.68).toFixed(1)}" class="muted" text-anchor="middle">${esc(text(hass, "no_forecast_yet"))}</text>`;
    }
  }
  let markBox = null;
  if (cheap) {
    const my = Math.min(y(cheap.price), y0);
    const label = `${formatWhen(hass, cheap.start)} · ${formatPrice(hass, cheap.price, price.currency, true)}`;
    const place = labelPlace(mx, label, width);
    const w = String(label).length * 6.6;
    const x0 = place.anchor === "start" ? place.x : place.anchor === "end" ? place.x - w : place.x - w / 2;
    markBox = { x0, x1: x0 + w, y: my - 14 };
    out += `<path d="M${(mx - 5).toFixed(1)} ${(my - 10).toFixed(1)} l5 6 l5 -6z" fill="var(--primary-text-color)"/>`;
    out += `<text x="${place.x.toFixed(1)}" y="${(my - 14).toFixed(1)}" class="mark" text-anchor="${place.anchor}">${esc(label)}</text>`;
  }
  // The highest price as the scale, on the side away from the marker, and
  // left out where it would still run into the marker's label.
  const scaleText = formatPrice(hass, hi, price.currency, true);
  const sw = scaleText.length * 6;
  const sy = y(hi) - 5;
  const clear = (left) => {
    if (!markBox || Math.abs(markBox.y - sy) >= 18) return true;
    const x0 = left ? 2 : width - 2 - sw;
    return x0 + sw < markBox.x0 || x0 > markBox.x1;
  };
  const preferLeft = mx > width / 2;
  const side = clear(preferLeft) ? preferLeft : clear(!preferLeft) ? !preferLeft : null;
  const scale = side === null
    ? ""
    : `<text class="halo" x="${side ? 2 : width - 2}" y="${sy.toFixed(1)}" text-anchor="${side ? "start" : "end"}">${esc(scaleText)}</text>`;
  const zero = lo < 0 ? `<line x1="0" x2="${width}" y1="${y0.toFixed(1)}" y2="${y0.toFixed(1)}" stroke="var(--primary-text-color)" stroke-width="0.8" stroke-dasharray="3 3" opacity="0.6"/>` : "";
  const axis = ticks
    .map((tick) => {
      const tx = x(tick.at);
      const anchor = tx < 20 ? "start" : tx > width - 20 ? "end" : "middle";
      return `<text x="${tx.toFixed(1)}" y="${height + 14}" class="muted" text-anchor="${anchor}">${esc(tick.label)}</text>`;
    })
    .join("");
  return `<svg width="${width}" height="${height + 18}" role="img" aria-hidden="true">
    <defs><pattern id="hatch-${uid}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="var(--divider-color)" stroke-width="2"/></pattern></defs>
    ${out}${zero}<line x1="0" x2="${width}" y1="${height}" y2="${height}" stroke="var(--divider-color)"/>${scale}${axis}</svg>`;
}

const PRICE_CSS = `
  /* In narrow cards the price moves under the name. */
  .head { flex-wrap: wrap; row-gap: 0; }
  .now { font-size: 22px; font-weight: 500; color: var(--primary-text-color); white-space: nowrap; }
  /* The licence wraps rather than being cut: "CC BY 4.0" has to stay. */
  .credit { margin-top: 2px; flex: none; }
`;

class EcsPriceCard extends EcsElement {
  static css = PRICE_CSS;
  static defaults = { hours: 24 };
  static options = [{ name: "hours", selector: { select: { options: ["12", "24"], mode: "dropdown" } } }];

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, rows: 4, min_columns: 6, min_rows: 3, max_rows: 6 };
  }

  render(hass, country) {
    const price = country.price;
    if (!price) {
      return this.card(country, "share", `<div class="head"><span class="name">${esc(country.name)}</span></div><div class="placeholder">${esc(text(hass, "no_price"))}</div>`);
    }
    const now = price.available ? formatPrice(hass, price.now, price.currency) : unavailableWord(hass);
    const head = `<div class="head"><span class="name">${esc(country.name)}</span><span class="now">${esc(now)}</span></div>`;
    const hours = Number(this._config.hours) === 12 ? 12 : 24;
    const narrow = (this._size.width || 480) < 360;
    // Narrow: only the time, so the line does not push the axis out of the card.
    const cheapText = narrow && price.cheapest
      ? text(hass, "cheapest_at", { time: formatWhen(hass, price.cheapest.time) })
      : cheapestLine(hass, price);
    // Narrow and below four rows the chart needs the room; its marker names
    // the cheapest time anyway.
    const low = this.rowsHeight() < 4 * 56 + 3 * 8;
    const sub = narrow && low ? "" : `<div class="sub">${esc(cheapText || text(hass, "price"))}</div>`;
    const from = new Date();
    const to = new Date(from.getTime() + hours * HOUR);
    this._draw = {
      chart: (width, height) =>
        priceChart(hass, this._uid, country, {
          from,
          to,
          width,
          height: height - 18,
          ticks: hourTicks(hass, from, to, narrow ? hours / 3 : hours / 4, text(hass, "now")),
          band: country.window,
        }),
    };
    // The licence of the prices; narrow cards leave it to the more-info dialog.
    const credit = price.credit && !narrow ? `<div class="credit">${creditHtml(price.credit)}</div>` : "";
    return this.card(country, "price", `${head}${sub}<div class="slot" data-slot="chart" style="margin-top:8px;min-height:80px"></div>${credit}`, `${country.name}, ${text(hass, "price")} ${now}`);
  }
}

// ---------- registration ----------

const CARDS = [
  ["energy-charts-signal-tile-card", EcsTileCard, "Energy-Charts Signal: signal tile", "The traffic signal and renewable share now, and when it turns green next."],
  ["energy-charts-signal-best-time-card", EcsBestTimeCard, "Energy-Charts Signal: best time", "The greenest time ahead, with its share and signal."],
  ["energy-charts-signal-bars-card", EcsBarsCard, "Energy-Charts Signal: share bars", "The next 12 or 24 hours as bars in the colours of the signal."],
  ["energy-charts-signal-phases-card", EcsPhasesCard, "Energy-Charts Signal: phase list", "The coming green, yellow and red phases as a list."],
  ["energy-charts-signal-two-day-card", EcsTwoDayCard, "Energy-Charts Signal: today and tomorrow", "Today and tomorrow as bar charts, with the greenest times."],
  ["energy-charts-signal-sources-card", EcsSourcesCard, "Energy-Charts Signal: source mix", "Solar, wind and other renewables for the next 24 hours."],
  ["energy-charts-signal-price-card", EcsPriceCard, "Energy-Charts Signal: day-ahead price", "The day-ahead price of the next 12 or 24 hours, in the colours of the signal."],
];
const BADGES = [
  ["energy-charts-signal-badge", EcsSignalBadge, "Energy-Charts Signal: signal", "The traffic signal and renewable share now."],
  ["energy-charts-signal-best-time-badge", EcsBestTimeBadge, "Energy-Charts Signal: best time", "The greenest time ahead."],
  ["energy-charts-signal-price-badge", EcsPriceBadge, "Energy-Charts Signal: price", "The day-ahead price now and the cheapest time ahead."],
];

const DOCS = "https://github.com/dabo53ck/energy-charts-signal-ha#dashboard-cards";

function register(list, registry) {
  window[registry] = window[registry] || [];
  for (const [tag, cls, name, description] of list) {
    if (!customElements.get(tag)) customElements.define(tag, cls);
    if (!window[registry].some((entry) => entry.type === tag)) {
      window[registry].push({ type: tag, name, description, preview: true, documentationURL: DOCS });
    }
  }
}

register(CARDS, "customCards");
register(BADGES, "customBadges");
