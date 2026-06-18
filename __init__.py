"""VGN Departures – Home Assistant Integration."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_SCAN_INTERVAL, Platform
from homeassistant.core import HomeAssistant

from .const import (
    DOMAIN,
    CONF_MAX_STOPS,
    CONF_MAX_DEPARTURES,
    DEFAULT_MAX_STOPS,
    DEFAULT_MAX_DEPARTURES,
    DEFAULT_SCAN_INTERVAL,
)
from .coordinator import VgnDeparturesCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Integration einrichten."""
    data = {**entry.data, **entry.options}

    coordinator = VgnDeparturesCoordinator(
        hass=hass,
        latitude=data[CONF_LATITUDE],
        longitude=data[CONF_LONGITUDE],
        max_stops=data.get(CONF_MAX_STOPS, DEFAULT_MAX_STOPS),
        max_departures=data.get(CONF_MAX_DEPARTURES, DEFAULT_MAX_DEPARTURES),
        scan_interval=data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
    )

    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Integration entfernen."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Integration neu laden (nach Options-Änderung)."""
    await async_unload_entry(hass, entry)
    await async_setup_entry(hass, entry)
