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
