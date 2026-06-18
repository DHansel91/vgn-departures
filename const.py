"""Constants für die VGN Departures Integration."""

DOMAIN = "vgn_departures"

# DEFAS-BEG Endpunkt (Bayern-weit: VGN, RVV, MVV, ...)
API_BASE_URL = "https://mobile.defas-fgi.de/beg"

# Config-Keys
CONF_MAX_STOPS = "max_stops"
CONF_MAX_DEPARTURES = "max_departures"

# Defaults
DEFAULT_NAME = "VGN Abfahrten"
DEFAULT_MAX_STOPS = 3
DEFAULT_MAX_DEPARTURES = 5
DEFAULT_SCAN_INTERVAL = 60  # Sekunden

# Attribute-Keys
ATTR_STOP_NAME = "stop_name"
ATTR_STOP_ID = "stop_id"
ATTR_DEPARTURES = "departures"
ATTR_LATITUDE = "latitude"
ATTR_LONGITUDE = "longitude"
ATTR_LAST_UPDATED = "last_updated"

# Departure-Keys
DEP_LINE = "line"
DEP_DIRECTION = "direction"
DEP_DEPARTURE_TIME = "departure_time"
DEP_REALTIME = "realtime"
DEP_DELAY = "delay_minutes"
DEP_PLATFORM = "platform"
DEP_TRANSPORT_TYPE = "transport_type"
