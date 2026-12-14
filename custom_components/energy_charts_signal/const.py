"""Constants for the Energy-Charts Signal integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "energy_charts_signal"

CONF_COUNTRY: Final = "country"
# Sent with every request. The API accepts it but does not use it yet
# ("reserved for future local-grid awareness"); it takes effect by itself
# once Energy-Charts starts to use it.
CONF_POSTAL_CODE: Final = "postal_code"

# The API makes a new forecast about every 15 minutes (``generated_at``).
UPDATE_INTERVAL: Final = timedelta(minutes=15)

# Length of the greenest window the sensors show, from the entry options as
# a duration selector value ({"hours": 2, "minutes": 0, "seconds": 0}).
CONF_WINDOW_DURATION: Final = "window_duration"
DEFAULT_WINDOW_DURATION: Final = timedelta(hours=2)
# Whole quarter hours, so a window ends on an interval boundary, when the
# entities update anyway. Twelve hours still fit into most forecasts.
WINDOW_STEP: Final = timedelta(minutes=15)
MAX_WINDOW_DURATION: Final = timedelta(hours=12)

SERVICE_FIND_GREENEST_WINDOW: Final = "find_greenest_window"

# Day-ahead price (off by default): the bidding zone from the entry options.
CONF_PRICE_ZONE: Final = "price_zone"
PRICE_ZONE_OFF: Final = "off"
# Fetched once an hour; after midday, when the next day's auction results
# come out, with every update until they are there.
PRICE_REFRESH: Final = timedelta(hours=1)
PRICE_NEXT_DAY_HOUR: Final = 12

# Bidding zones of the price endpoint per country, in the order the options
# list them.
# Countries missing here have no zone at Energy-Charts.
PRICE_ZONES: Final[dict[str, tuple[str, ...]]] = {
    "at": ("AT",),
    "be": ("BE",),
    "bg": ("BG",),
    "ch": ("CH",),
    "cz": ("CZ",),
    "de": ("DE-LU",),
    "dk": ("DK1", "DK2"),
    "ee": ("EE",),
    "es": ("ES",),
    "fi": ("FI",),
    "fr": ("FR",),
    "gr": ("GR",),
    "hr": ("HR",),
    "hu": ("HU",),
    "ie": ("IE(SEM)",),
    "it": (
        "IT-North",
        "IT-Centre-North",
        "IT-Centre-South",
        "IT-South",
        "IT-Calabria",
        "IT-Sicily",
        "IT-Sardinia",
    ),
    "lt": ("LT",),
    "lu": ("DE-LU",),
    "lv": ("LV",),
    "me": ("ME",),
    "nl": ("NL",),
    "no": ("NO1", "NO2", "NO3", "NO4", "NO5"),
    "pl": ("PL",),
    "pt": ("PT",),
    "ro": ("RO",),
    "rs": ("RS",),
    "se": ("SE1", "SE2", "SE3", "SE4"),
    "si": ("SI",),
    "sk": ("SK",),
    # UA-BEI (Burshtyn island) is listed by the API but answers HTTP 404.
    "ua": ("UA-IPS",),
}

# Places in the zones of countries with several, so the choice is clear
# without knowing the codes. Local names, the same in every language.
PRICE_ZONE_PLACES: Final[dict[str, str]] = {
    "DK1": "Jylland, Fyn",
    "DK2": "Sjælland",
    "NO1": "Oslo",
    "NO2": "Kristiansand",
    "NO3": "Trondheim",
    "NO4": "Tromsø",
    "NO5": "Bergen",
    "SE1": "Luleå",
    "SE2": "Sundsvall",
    "SE3": "Stockholm",
    "SE4": "Malmö",
}

ATTRIBUTION: Final = "Data: energy-charts.info (Fraunhofer ISE), CC BY 4.0"
WEBSITE_URL: Final = "https://www.energy-charts.info"

# Countries of the API with their English names (used for the entry title).
# Left out: "eu" and "all" (aggregates, no data). The API also knows
# countries that send no data at times; the config flow rejects those
# while they are empty. Kosovo ("xk") is not an ISO 3166-1 code, so Home
# Assistant's country selector lacks it; the config flow uses its own list.
COUNTRIES: Final[dict[str, str]] = {
    "at": "Austria",
    "ba": "Bosnia and Herzegovina",
    "be": "Belgium",
    "bg": "Bulgaria",
    "ch": "Switzerland",
    "cy": "Cyprus",
    "cz": "Czechia",
    "de": "Germany",
    "dk": "Denmark",
    "ee": "Estonia",
    "es": "Spain",
    "fi": "Finland",
    "fr": "France",
    "ge": "Georgia",
    "gr": "Greece",
    "hr": "Croatia",
    "hu": "Hungary",
    "ie": "Ireland",
    "it": "Italy",
    "lt": "Lithuania",
    "lu": "Luxembourg",
    "lv": "Latvia",
    "md": "Moldova",
    "me": "Montenegro",
    "mk": "North Macedonia",
    "nl": "Netherlands",
    "no": "Norway",
    "pl": "Poland",
    "pt": "Portugal",
    "ro": "Romania",
    "rs": "Serbia",
    "se": "Sweden",
    "si": "Slovenia",
    "sk": "Slovakia",
    "ua": "Ukraine",
    "uk": "United Kingdom",
    "xk": "Kosovo",
}

# Home Assistant country codes (ISO 3166-1) that the API spells differently.
HA_COUNTRY_ALIASES: Final[dict[str, str]] = {"gb": "uk"}
