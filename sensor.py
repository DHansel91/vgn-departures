"""Sensor-Entities für VGN Departures."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    ATTR_STOP_NAME,
    ATTR_STOP_ID,
    ATTR_DEPARTURES,
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    ATTR_LAST_UPDATED,
    DEFAULT_NAME,
    DEP_LINE,
    DEP_DIRECTION,
    DEP_DEPARTURE_TIME,
    DEP_DELAY,
)
from .coordinator import VgnDeparturesCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Sensor-Entities erstellen."""
    coordinator: VgnDeparturesCoordinator = hass.data[DOMAIN][entry.entry_id]
    integration_name = entry.data.get(CONF_NAME, DEFAULT_NAME)

    entities = []
    if coordinator.data:
        for idx, _stop_data in enumerate(coordinator.data):
            entities.append(
                VgnStopSensor(
                    coordinator=coordinator,
                    entry_id=entry.entry_id,
                    stop_index=idx,
                    integration_name=integration_name,
                )
            )

    async_add_entities(entities, True)


class VgnStopSensor(CoordinatorEntity, SensorEntity):
    """Sensor für eine ÖPNV-Haltestelle mit Abfahrtszeiten."""

    _attr_translation_key = "departures"

    def __init__(
        self,
        coordinator: VgnDeparturesCoordinator,
        entry_id: str,
        stop_index: int,
        integration_name: str,
    ) -> None:
        super().__init__(coordinator)
        self._stop_index = stop_index
        self._entry_id = entry_id
        self._integration_name = integration_name

    @property
    def _stop_data(self) -> dict | None:
        if self.coordinator.data and self._stop_index < len(self.coordinator.data):
            return self.coordinator.data[self._stop_index]
        return None

    @property
    def unique_id(self) -> str:
        stop_id = self._stop_data.get("id", self._stop_index) if self._stop_data else self._stop_index
        return f"{self._entry_id}_stop_{stop_id}"

    @property
    def name(self) -> str:
        if self._stop_data:
            return f"{self._integration_name}: {self._stop_data.get('name', 'Haltestelle')}"
        return f"{self._integration_name}: Haltestelle {self._stop_index + 1}"

    @property
    def native_value(self) -> str | None:
        """Nächste Abfahrt als Hauptwert."""
        if not self._stop_data:
            return None
        departures = self._stop_data.get("departures", [])
        if not departures:
            return "Keine Abfahrten"
        next_dep = departures[0]
        line = next_dep.get(DEP_LINE, "?")
        direction = next_dep.get(DEP_DIRECTION, "")
        dep_time_str = next_dep.get(DEP_DEPARTURE_TIME)
        delay = next_dep.get(DEP_DELAY, 0)

        if dep_time_str:
            try:
                dep_time = datetime.fromisoformat(dep_time_str)
                now = datetime.now()
                minutes_left = int((dep_time - now).total_seconds() / 60)
                if minutes_left < 1:
                    time_str = "Jetzt"
                else:
                    time_str = f"{minutes_left} min"
            except ValueError:
                time_str = dep_time_str
        else:
            time_str = "?"

        delay_str = f" (+{delay})" if delay > 0 else ""
        return f"Linie {line} → {direction}: {time_str}{delay_str}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Alle Daten als Attribute für die Card."""
        if not self._stop_data:
            return {}
        return {
            ATTR_STOP_NAME: self._stop_data.get("name"),
            ATTR_STOP_ID: self._stop_data.get("id"),
            ATTR_LATITUDE: self._stop_data.get("latitude"),
            ATTR_LONGITUDE: self._stop_data.get("longitude"),
            ATTR_DEPARTURES: self._stop_data.get("departures", []),
            ATTR_LAST_UPDATED: datetime.now().isoformat(),
        }

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and self._stop_data is not None
