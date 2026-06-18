"""DataUpdateCoordinator für VGN Departures."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    DM_URL,
    VgnApiError,
    _extract_stops_from_dm_response,
    _parse_departures,
    find_nearby_stops,
    get_departures,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class VgnDeparturesCoordinator(DataUpdateCoordinator):
    """Koordiniert alle API-Abfragen für eine Konfiguration."""

    def __init__(
        self,
        hass: HomeAssistant,
        latitude: float,
        longitude: float,
        max_stops: int,
        max_departures: int,
        scan_interval: int,
    ) -> None:
        self.latitude = latitude
        self.longitude = longitude
        self.max_stops = max_stops
        self.max_departures = max_departures

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )

    async def _async_update_data(self) -> list[dict[str, Any]]:
        """Alle Haltestellen und ihre Abfahrten laden."""
        session = async_get_clientsession(self.hass)

        try:
            stops = await find_nearby_stops(
                session,
                self.latitude,
                self.longitude,
                self.max_stops,
            )
        except VgnApiError as err:
            raise UpdateFailed(f"Haltestellen-Abfrage fehlgeschlagen: {err}") from err

        if not stops:
            _LOGGER.warning(
                "Keine Haltestellen über COORD/DM-Fallback gefunden für %s, %s – "
                "versuche direkten DM-Coord-Request",
                self.latitude, self.longitude,
            )
            stops = await self._dm_coord_full(session)

        if not stops:
            raise UpdateFailed(
                f"Keine Haltestellen in der Nähe von {self.latitude}, {self.longitude} "
                "gefunden. Bitte Koordinaten prüfen."
            )

        async def fetch_stop(stop: dict) -> dict:
            try:
                departures = await get_departures(
                    session,
                    stop["id"],
                    self.max_departures,
                )
                # Nur als letzten Fallback Eingabe-Koordinaten nutzen
                if not stop.get("latitude") or stop["latitude"] == 0.0:
                    stop["latitude"] = self.latitude
                if not stop.get("longitude") or stop["longitude"] == 0.0:
                    stop["longitude"] = self.longitude
            except VgnApiError as err:
                _LOGGER.warning("Abfahrten für %s fehlgeschlagen: %s", stop["name"], err)
                departures = []
            return {**stop, "departures": departures}

        results = await asyncio.gather(*[fetch_stop(s) for s in stops])
        return list(results)

    async def _dm_coord_full(self, session: aiohttp.ClientSession) -> list[dict]:
        """Letzter Fallback: DM_REQUEST mit coord.

        Nutzt itdOdvAssignedStops für echte Haltestellendaten.
        """
        coord_str = f"{self.longitude:.5f}:{self.latitude:.5f}:WGS84"
        now = datetime.now()
        params = {
            "outputFormat":           "JSON",
            "type_dm":                "coord",
            "name_dm":                coord_str,
            "coordOutputFormat":      "WGS84[DD.DDDDD]",
            "useRealtime":            "1",
            "mode":                   "direct",
            "deleteAssignedStops_dm": "0",   # 0 = itdOdvAssignedStops mitliefern
            "limit":                  str(self.max_departures),
            "itdDateDay":             now.strftime("%d"),
            "itdDateMonth":           now.strftime("%m"),
            "itdDateYear":            now.strftime("%Y"),
            "itdTimeHour":            now.strftime("%H"),
            "itdTimeMinute":          now.strftime("%M"),
        }

        try:
            async with session.get(
                DM_URL,
                params=params,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                resp.raise_for_status()
                data = await resp.json(content_type=None)
        except Exception as err:
            _LOGGER.error("DM-Coord-Vollabfrage fehlgeschlagen: %s", err)
            return []

        # Echte Haltestellen aus itdOdvAssignedStops
        stops = _extract_stops_from_dm_response(data, self.max_stops)

        if not stops:
            return []

        # Abfahrten aus derselben Response für den ersten Stop
        departures = _parse_departures(data, self.max_departures)
        stops[0]["departures"] = departures
        return stops
