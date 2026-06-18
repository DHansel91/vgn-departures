"""VGN / DEFAS-BEG API-Client."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import aiohttp

from .const import (
    API_BASE_URL,
    DEP_LINE,
    DEP_DIRECTION,
    DEP_DEPARTURE_TIME,
    DEP_REALTIME,
    DEP_DELAY,
    DEP_PLATFORM,
    DEP_TRANSPORT_TYPE,
)

_LOGGER = logging.getLogger(__name__)

COORD_URL = f"{API_BASE_URL}/XML_COORD_REQUEST"
DM_URL    = f"{API_BASE_URL}/XML_DM_REQUEST"

TRANSPORT_TYPE_MAP = {
    "0":  "Zug",
    "1":  "S-Bahn",
    "2":  "U-Bahn",
    "3":  "Stadtbahn",
    "4":  "Straßenbahn",
    "5":  "Bus",
    "6":  "Regionalbus",
    "7":  "Expressbus",
    "8":  "Seilbahn/Zahnradbahn",
    "9":  "Fähre",
    "10": "On-Demand-Verkehr",
    "11": "Sonstiges",
    "12": "Flugzeug",
    "13": "Nahverkehrszug",
    "14": "Fernverkehrszug",
    "15": "Fernverkehrszug (zuschlagspflichtig)",
    "16": "Fernverkehrszug (Spezialtarif)",
    "17": "Schienenersatzverkehr",
    "18": "Rail Shuttle",
    "19": "Bürgerbus",
    "20": "Rufbus",
    "21": "Reisebus",
}


class VgnApiError(Exception):
    """Fehler beim Abruf der VGN / DEFAS API."""


def _fix_encoding(s: str) -> str:
    """Korrigiert doppelt-encodierte UTF-8 Strings (z.B. 'JÃ¤gerstraÃŸe' → 'Jägerstraße').

    Die DEFAS API liefert manchmal Strings die als Windows-1252 dekodiert wurden,
    obwohl die Bytes eigentlich UTF-8 waren.
    """
    if not s:
        return s
    try:
        return s.encode("cp1252").decode("utf-8")
    except (UnicodeDecodeError, UnicodeEncodeError):
        try:
            return s.encode("latin-1").decode("utf-8")
        except (UnicodeDecodeError, UnicodeEncodeError):
            return s


# ---------------------------------------------------------------------------
# Haltestellen per Koordinate finden
# ---------------------------------------------------------------------------
async def find_nearby_stops(
    session: aiohttp.ClientSession,
    latitude: float,
    longitude: float,
    max_stops: int = 3,
) -> list[dict[str, Any]]:
    """Nächste Haltestellen per Koordinate via XML_COORD_REQUEST."""
    coord_str = f"{longitude:.5f}:{latitude:.5f}:WGS84"

    params = {
        "outputFormat":       "JSON",
        "coord":              coord_str,
        "coordOutputFormat":  "WGS84[DD.DDDDD]",
        "inclFilter":         "1",
        "type_1":             "STOP",
        "radius_1":           "500",
        "PAPIactionrequired": "1",
    }

    _LOGGER.debug("COORD_REQUEST params: %s", params)

    try:
        async with session.get(
            COORD_URL,
            params=params,
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json(content_type=None)
    except aiohttp.ClientError as err:
        raise VgnApiError(f"Verbindungsfehler COORD_REQUEST: {err}") from err
    except Exception as err:
        raise VgnApiError(f"Unbekannter Fehler: {err}") from err

    _LOGGER.debug("COORD_REQUEST response keys: %s", list(data.keys()) if isinstance(data, dict) else type(data))

    stops = _parse_coord_response(data, max_stops)

    if not stops:
        _LOGGER.debug("COORD_REQUEST leer – Fallback auf DM_REQUEST mit coord")
        stops = await _find_stops_via_dm(session, latitude, longitude, max_stops)

    return stops


def _parse_coord_response(data: dict, max_stops: int) -> list[dict[str, Any]]:
    """Parst die XML_COORD_REQUEST JSON-Antwort."""
    stops = []

    locations = data.get("locations", [])
    if not locations:
        cir = data.get("coordInfoRequest", {})
        locations = cir.get("coordInfoItemList", [])

    for loc in locations[:max_stops]:
        stop = _extract_stop_from_location(loc)
        if stop:
            stops.append(stop)

    return stops


def _extract_stop_from_location(loc: dict) -> dict | None:
    """Extrahiert Stop-Daten aus einem Location-Objekt (COORD_REQUEST)."""
    if not isinstance(loc, dict):
        return None

    stop_id = (
        loc.get("id")
        or loc.get("stateless")
        or (loc.get("ref") or {}).get("id")
        or ""
    )
    if not stop_id:
        return None

    name = _fix_encoding(loc.get("name") or loc.get("object") or "Haltestelle")

    coord = loc.get("coord") or loc.get("ref", {}).get("coords", "")
    lat, lon = _extract_coords(coord)

    return {"id": str(stop_id), "name": name, "latitude": lat, "longitude": lon}


def _extract_coords(coord_raw: Any) -> tuple[float, float]:
    """Koordinaten aus verschiedenen Formaten extrahieren.

    Unterstützte Formate:
      [lon, lat]                 → Liste (EFA Standard)
      {"x": lon, "y": lat}      → Dict
      "12.15680:49.67850:WGS84" → EFA-String lon:lat:WGS84
      "12.15680,49.67850"       → Komma-getrennt lon,lat
    """
    try:
        if isinstance(coord_raw, list) and len(coord_raw) >= 2:
            # EFA liefert [lon, lat]
            return float(coord_raw[1]), float(coord_raw[0])
        if isinstance(coord_raw, dict):
            lat = coord_raw.get("y") or coord_raw.get("lat") or 0
            lon = coord_raw.get("x") or coord_raw.get("lon") or 0
            return float(lat), float(lon)
        if isinstance(coord_raw, str) and coord_raw:
            # Trenne an Komma UND Doppelpunkt, filtere nicht-numerische Teile (z.B. "WGS84")
            nums = []
            for part in coord_raw.replace(",", " ").replace(":", " ").split():
                try:
                    nums.append(float(part))
                except ValueError:
                    pass
            if len(nums) >= 2:
                # EFA-Format: lon zuerst, dann lat
                return nums[1], nums[0]
    except (ValueError, TypeError, IndexError):
        pass
    return 0.0, 0.0


async def _find_stops_via_dm(
    session: aiohttp.ClientSession,
    latitude: float,
    longitude: float,
    max_stops: int,
) -> list[dict[str, Any]]:
    """Fallback: DM_REQUEST mit type_dm=coord.

    Liefert echte Haltestellen aus dm.itdOdvAssignedStops,
    nicht den Eingabe-Koordinatenpunkt aus dm.points.
    """
    coord_str = f"{longitude:.5f}:{latitude:.5f}:WGS84"
    params = {
        "outputFormat":           "JSON",
        "type_dm":                "coord",
        "name_dm":                coord_str,
        "coordOutputFormat":      "WGS84[DD.DDDDD]",
        "useRealtime":            "1",
        "mode":                   "direct",
        "deleteAssignedStops_dm": "0",   # 0 = liefert itdOdvAssignedStops mit
        "limit":                  "1",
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
        _LOGGER.warning("DM Fallback fehlgeschlagen: %s", err)
        return []

    _LOGGER.debug("DM Fallback response keys: %s", list(data.keys()) if isinstance(data, dict) else type(data))

    return _extract_stops_from_dm_response(data, max_stops)


def _extract_stops_from_dm_response(data: dict, max_stops: int) -> list[dict]:
    """Extrahiert echte Haltestellen aus DM_REQUEST via itdOdvAssignedStops.

    Echte API-Antwort-Struktur (aus dem JSON-Dump bestätigt):
      data["dm"]["itdOdvAssignedStops"] = [
        {
          "stopID": "94200014",
          "name": "JÃ¤gerstraÃŸe",
          "nameWithPlace": "Weiden JÃ¤gerstraÃŸe",
          "place": "Weiden (Oberpf)",
          "x": "12.143264",   ← Longitude als String
          "y": "49.655594",   ← Latitude als String
          ...
        }
      ]
    """
    stops = []

    dm = data.get("dm", {})
    assigned = dm.get("itdOdvAssignedStops", [])

    # Kann ein einzelnes Dict sein statt Liste
    if isinstance(assigned, dict):
        assigned = [assigned]

    for stop_raw in assigned[:max_stops]:
        if not isinstance(stop_raw, dict):
            continue

        stop_id = str(stop_raw.get("stopID") or stop_raw.get("gid") or "")
        if not stop_id:
            continue

        # nameWithPlace bevorzugen (z.B. "Weiden Jägerstraße" statt nur "Jägerstraße")
        name = _fix_encoding(
            stop_raw.get("nameWithPlace")
            or stop_raw.get("name")
            or "Haltestelle"
        )

        # x = Longitude, y = Latitude (EFA-Konvention)
        try:
            lon = float(stop_raw.get("x") or 0)
            lat = float(stop_raw.get("y") or 0)
        except (ValueError, TypeError):
            lon, lat = 0.0, 0.0

        stops.append({
            "id":        stop_id,
            "name":      name,
            "latitude":  lat,
            "longitude": lon,
        })

    if not stops:
        # Letzter Fallback: stopID + Name aus departureList
        dep_list = data.get("departureList", [])
        if dep_list:
            if isinstance(dep_list, dict):
                dep_list = [dep_list]
            first = dep_list[0]
            stop_id = str(first.get("stopID") or "")
            name = _fix_encoding(first.get("stopName") or "Haltestelle")
            try:
                lon = float(first.get("x") or 0)
                lat = float(first.get("y") or 0)
            except (ValueError, TypeError):
                lon, lat = 0.0, 0.0
            if stop_id:
                stops.append({"id": stop_id, "name": name, "latitude": lat, "longitude": lon})

    return stops


# ---------------------------------------------------------------------------
# Abfahrten für eine Haltestelle via XML_DM_REQUEST
# ---------------------------------------------------------------------------
async def get_departures(
    session: aiohttp.ClientSession,
    stop_id: str,
    max_departures: int = 5,
) -> list[dict[str, Any]]:
    """Abfahrtszeiten via XML_DM_REQUEST für eine Stop-ID."""
    now = datetime.now()

    params = {
        "outputFormat":           "JSON",
        "type_dm":                "stopID",
        "name_dm":                stop_id,
        "coordOutputFormat":      "WGS84[DD.DDDDD]",
        "useRealtime":            "1",
        "itdDateTimeDepArr":      "dep",
        "mode":                   "direct",
        "deleteAssignedStops_dm": "1",
        "limit":                  str(max_departures),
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
    except aiohttp.ClientError as err:
        raise VgnApiError(f"Verbindungsfehler DM_REQUEST: {err}") from err
    except Exception as err:
        raise VgnApiError(f"Unbekannter Fehler: {err}") from err

    return _parse_departures(data, max_departures)


def _parse_departures(data: dict, max_departures: int) -> list[dict[str, Any]]:
    """Parst departureList aus DM_REQUEST JSON.

    Echte Struktur (aus JSON-Dump bestätigt):
      dep["stopName"]      = "Weiden JÃ¤gerstraÃŸe"
      dep["stopID"]        = "94200014"
      dep["x"]             = "12.143264"   (Longitude)
      dep["y"]             = "49.655594"   (Latitude)
      dep["platform"]      = "1"
      dep["servingLine"]["number"]   = "1901"
      dep["servingLine"]["direction"] = "Hammerweg"
      dep["servingLine"]["motType"]  = "5"
      dep["dateTime"]      = {"day":"11","hour":"7","minute":"35",...}
      dep["realDateTime"]  = {...}  (nur wenn Echtzeit)
    """
    departures = []

    dep_list = data.get("departureList", [])
    if not dep_list:
        return []

    if isinstance(dep_list, dict):
        dep_list = [dep_list]

    for dep in dep_list[:max_departures]:
        if not isinstance(dep, dict):
            continue

        dep_time = _parse_efa_datetime(dep.get("dateTime", {}))
        rt_time  = _parse_efa_datetime(dep.get("realDateTime", {}))

        delay = 0
        if dep_time and rt_time:
            diff_secs = (rt_time - dep_time).total_seconds()
            delay = max(0, int(diff_secs / 60))

        serving        = dep.get("servingLine", {})
        line           = (
            serving.get("number")
            or serving.get("symbol")
            or serving.get("name")
            or dep.get("lineNumber")
            or "?"
        )
        direction      = _fix_encoding(serving.get("direction") or serving.get("dest") or "")
        mot            = str(serving.get("motType", serving.get("MotType", "")))
        transport_type = TRANSPORT_TYPE_MAP.get(mot, "ÖPNV")
        platform       = dep.get("platform") or dep.get("platformName") or ""

        # Realtime: entweder realDateTime vorhanden ODER servingLine.realtime == "1"
        is_realtime = (rt_time is not None) or (serving.get("realtime") == "1")
        effective_time = rt_time or dep_time

        if line != "?":
            departures.append({
                DEP_LINE:           line,
                DEP_DIRECTION:      direction,
                DEP_DEPARTURE_TIME: effective_time.isoformat() if effective_time else None,
                DEP_REALTIME:       is_realtime,
                DEP_DELAY:          delay,
                DEP_PLATFORM:       platform,
                DEP_TRANSPORT_TYPE: transport_type,
            })

    return departures


def _parse_efa_datetime(dt: dict | None) -> datetime | None:
    """EFA datetime-Objekt → Python datetime."""
    if not dt:
        return None
    try:
        year   = int(dt.get("year",   0) or 0)
        month  = int(dt.get("month",  0) or 0)
        day    = int(dt.get("day",    0) or 0)
        hour   = int(dt.get("hour",   0) or 0)
        minute = int(dt.get("minute", 0) or 0)
        if year >= 2000 and month and day:
            return datetime(year, month, day, hour, minute)
    except (ValueError, TypeError):
        pass
    return None
