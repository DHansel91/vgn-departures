"""Config Flow für VGN Departures."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME, CONF_SCAN_INTERVAL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv

from .api import find_nearby_stops, VgnApiError
from .const import (
    DOMAIN,
    DEFAULT_NAME,
    DEFAULT_MAX_STOPS,
    DEFAULT_MAX_DEPARTURES,
    DEFAULT_SCAN_INTERVAL,
    CONF_MAX_STOPS,
    CONF_MAX_DEPARTURES,
)

_LOGGER = logging.getLogger(__name__)


class VgnDeparturesConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """VGN Departures Config Flow."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Schritt 1: Koordinaten & Einstellungen eingeben."""
        errors: dict[str, str] = {}

        home_lat = self.hass.config.latitude
        home_lon = self.hass.config.longitude

        if user_input is not None:
            try:
                session = async_get_clientsession(self.hass)
                stops = await find_nearby_stops(
                    session,
                    user_input[CONF_LATITUDE],
                    user_input[CONF_LONGITUDE],
                    max_stops=1,
                )
                if not stops:
                    errors["base"] = "no_stops_found"
                else:
                    return self.async_create_entry(
                        title=user_input.get(CONF_NAME, DEFAULT_NAME),
                        data=user_input,
                    )
            except VgnApiError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                errors["base"] = "unknown"

        schema = vol.Schema(
            {
                vol.Optional(CONF_NAME, default=DEFAULT_NAME): cv.string,
                vol.Required(CONF_LATITUDE, default=home_lat): cv.latitude,
                vol.Required(CONF_LONGITUDE, default=home_lon): cv.longitude,
                vol.Optional(CONF_MAX_STOPS, default=DEFAULT_MAX_STOPS): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=10)
                ),
                vol.Optional(CONF_MAX_DEPARTURES, default=DEFAULT_MAX_DEPARTURES): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=20)
                ),
                vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
                    vol.Coerce(int), vol.Range(min=30, max=3600)
                ),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Options Flow zurückgeben."""
        return VgnDeparturesOptionsFlow()


class VgnDeparturesOptionsFlow(config_entries.OptionsFlow):
    """Options Flow: Einstellungen nach Setup ändern."""

    # KEIN __init__ mit config_entry – HA 2024.x stellt self.config_entry automatisch bereit.

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = self.config_entry.options or self.config_entry.data

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_MAX_STOPS,
                    default=current.get(CONF_MAX_STOPS, DEFAULT_MAX_STOPS),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=10)),
                vol.Optional(
                    CONF_MAX_DEPARTURES,
                    default=current.get(CONF_MAX_DEPARTURES, DEFAULT_MAX_DEPARTURES),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=20)),
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=current.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(vol.Coerce(int), vol.Range(min=30, max=3600)),
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema)
