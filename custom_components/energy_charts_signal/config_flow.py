"""Config flow for Energy-Charts Signal: country, optional postal code."""

from __future__ import annotations

import logging
import re
from typing import Any

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import translation
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    DurationSelector,
    DurationSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from homeassistant.util import dt as dt_util

from .api import EcsClient, EcsConnectionError, EcsError
from .const import (
    CONF_COUNTRY,
    CONF_POSTAL_CODE,
    CONF_WINDOW_DURATION,
    COUNTRIES,
    DOMAIN,
    HA_COUNTRY_ALIASES,
)
from .coordinator import EcsConfigEntry
from .window import from_duration, option_duration, to_duration, valid_duration

try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.9
    import voluptuous as vol  # type: ignore[no-redef]

_LOGGER = logging.getLogger(__name__)

# Postal codes of the countries the API covers: digits, letters, spaces
# and hyphens (for example "10117", "1010", "SW1A 1AA", "00-950").
_POSTAL_CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 -]{1,9}$")

_COUNTRY_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=list(COUNTRIES),
        mode=SelectSelectorMode.DROPDOWN,
        translation_key=CONF_COUNTRY,
        sort=True,
    )
)
_TEXT = TextSelector()
_DURATION = DurationSelector(DurationSelectorConfig(enable_day=False))


def _default_country(hass: HomeAssistant) -> str | None:
    """The country of the Home Assistant instance, if the API has it."""
    country = (hass.config.country or "").lower()
    country = HA_COUNTRY_ALIASES.get(country, country)
    return country if country in COUNTRIES else None


def _clean_postal_code(user_input: dict[str, Any]) -> str | None:
    value = " ".join(str(user_input.get(CONF_POSTAL_CODE) or "").split())
    return value or None


async def _async_test(
    hass: HomeAssistant, country: str, postal_code: str | None
) -> dict[str, str]:
    """Fetch the signal once; return the form errors."""
    client = EcsClient(async_get_clientsession(hass))
    try:
        forecast = await client.get_signal(country, postal_code)
    except EcsConnectionError:
        return {"base": "cannot_connect"}
    except EcsError:
        _LOGGER.exception("Unexpected answer from the Energy-Charts API")
        return {"base": "unknown"}
    # No data at all, or only for the past (some countries arrive late):
    # the entities would never be available.
    now = dt_util.utcnow()
    if not any(item.start <= now < item.end for item in forecast.intervals):
        last = forecast.intervals[-1].end.isoformat() if forecast.intervals else "none"
        _LOGGER.debug(
            "%s: Setup refused, the API has no data for the current time "
            "(%d intervals, last end: %s)",
            country,
            len(forecast.intervals),
            last,
        )
        return {CONF_COUNTRY: "no_data"}
    return {}


async def _async_country_name(hass: HomeAssistant, country: str) -> str:
    """Name of the country in Home Assistant's language, else in English."""
    names = await translation.async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )
    key = f"component.{DOMAIN}.selector.country.options.{country}"
    return names.get(key, COUNTRIES[country])


class EcsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up Energy-Charts Signal for one country."""

    VERSION = 1
    MINOR_VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: EcsConfigEntry) -> EcsOptionsFlow:
        """Return the options flow."""
        return EcsOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the country and an optional postal code, then test them."""
        errors: dict[str, str] = {}
        if user_input is not None:
            country = str(user_input[CONF_COUNTRY])
            postal_code = _clean_postal_code(user_input)
            await self.async_set_unique_id(country)
            self._abort_if_unique_id_configured()
            if postal_code is not None and not _POSTAL_CODE_RE.match(postal_code):
                errors[CONF_POSTAL_CODE] = "invalid_postal_code"
            else:
                errors = await _async_test(self.hass, country, postal_code)
            if not errors:
                name = await _async_country_name(self.hass, country)
                return self.async_create_entry(
                    title=f"Energy-Charts {name}",
                    data={CONF_COUNTRY: country},
                    options={CONF_POSTAL_CODE: postal_code} if postal_code else {},
                )
        suggested = (
            user_input
            if user_input is not None
            else {CONF_COUNTRY: _default_country(self.hass)}
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_COUNTRY): _COUNTRY_SELECTOR,
                        vol.Optional(CONF_POSTAL_CODE): _TEXT,
                    }
                ),
                suggested,
            ),
            errors=errors,
        )


class EcsOptionsFlow(OptionsFlowWithReload):
    """Change the postal code and the length of the greenest window."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the postal code (empty removes it) and the window length."""
        errors: dict[str, str] = {}
        if user_input is not None:
            postal_code = _clean_postal_code(user_input)
            duration = to_duration(user_input.get(CONF_WINDOW_DURATION))
            if postal_code is not None and not _POSTAL_CODE_RE.match(postal_code):
                errors[CONF_POSTAL_CODE] = "invalid_postal_code"
            if duration is None or not valid_duration(duration):
                errors[CONF_WINDOW_DURATION] = "invalid_window_duration"
            if not errors and duration is not None:
                data: dict[str, Any] = {CONF_WINDOW_DURATION: from_duration(duration)}
                if postal_code is not None:
                    data[CONF_POSTAL_CODE] = postal_code
                return self.async_create_entry(data=data)
        suggested = (
            user_input
            if user_input is not None
            else {
                **self.config_entry.options,
                CONF_WINDOW_DURATION: from_duration(
                    option_duration(self.config_entry.options)
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Optional(CONF_POSTAL_CODE): _TEXT,
                        vol.Required(CONF_WINDOW_DURATION): _DURATION,
                    }
                ),
                suggested,
            ),
            errors=errors,
        )
