# VGN Departures (Bayern) – Home Assistant Integration

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![GitHub release](https://img.shields.io/github/v/release/DHansel91/vgn-departures)](https://github.com/DHansel91/vgn-departures/releases)
[![Validate](https://img.shields.io/github/actions/workflow/status/DHansel91/vgn-departures/validate.yml?branch=main&label=validate)](https://github.com/DHansel91/vgn-departures/actions/workflows/validate.yml)

Eine Home Assistant HACS-Integration, die ÖPNV-Abfahrtszeiten über die
**DEFAS-BEG-API** (EFA) abruft. Trotz des Namens „VGN" funktioniert sie
**bayernweit** – also auch für RVV, MVV, VGN, AVV und weitere Verbünde, die an
DEFAS angeschlossen sind.

Du gibst lediglich Koordinaten an; die Integration findet automatisch die nächsten
Haltestellen und legt pro Haltestelle einen Sensor mit den nächsten Abfahrten an.

## Features

- Findet automatisch die **nächsten Haltestellen** anhand von Koordinaten
- Ein **Sensor pro Haltestelle** mit der nächsten Abfahrt als Status
- **Echtzeitdaten** inkl. Verspätungsminuten (sofern vom Verbund geliefert)
- Alle Abfahrten (Linie, Richtung, Zeit, Gleis/Steig, Verkehrsmittel) als Attribute
- Konfigurierbar: Anzahl Haltestellen, Abfahrten pro Haltestelle, Aktualisierungsintervall
- Nachträglich änderbar über den **Optionen**-Dialog

## Installation via HACS

1. HACS öffnen → *Integrationen* → Drei-Punkte-Menü → *Benutzerdefinierte Repositories*
2. Repository-URL eintragen: `https://github.com/DHansel91/vgn-departures`
3. Typ: **Integration** → Hinzufügen
4. „VGN Departures" suchen und installieren
5. Home Assistant neu starten

### Manuelle Installation

Den Ordner `vgn_departures` nach `config/custom_components/vgn_departures` kopieren
und Home Assistant neu starten.

## Einrichtung

1. *Einstellungen* → *Geräte & Dienste* → *Integration hinzufügen*
2. „VGN Departures" suchen
3. Koordinaten eintragen (Standardwert = HA-Standort) und Limits festlegen

| Feld | Beschreibung | Standard |
|---|---|---|
| `name` | Name der Integration (Präfix der Sensoren) | „VGN Abfahrten" |
| `latitude` / `longitude` | Suchkoordinaten | HA-Standort |
| `max_stops` | Max. Anzahl gefundener Haltestellen (1–10) | 3 |
| `max_departures` | Max. Abfahrten pro Haltestelle (1–20) | 5 |
| `scan_interval` | Aktualisierungsintervall in Sekunden (30–3600) | 60 |

## Sensoren

Pro gefundener Haltestelle entsteht ein Sensor, z. B.
`sensor.vgn_abfahrten_weiden_jagerstrasse`.

| Feld | Beschreibung |
|---|---|
| `state` | Nächste Abfahrt, z. B. `Linie 1901 → Hammerweg: 4 min (+1)` |
| `stop_name` / `stop_id` | Name und ID der Haltestelle |
| `latitude` / `longitude` | Koordinaten der Haltestelle |
| `departures` | Liste aller Abfahrten (siehe unten) |
| `last_updated` | Zeitpunkt der letzten Aktualisierung |

Jeder Eintrag in `departures`:

| Schlüssel | Beschreibung |
|---|---|
| `line` | Liniennummer/-symbol |
| `direction` | Fahrtrichtung / Ziel |
| `departure_time` | Abfahrtszeit (ISO 8601) |
| `realtime` | `true` = Echtzeitdaten |
| `delay_minutes` | Verspätung in Minuten |
| `platform` | Gleis / Steig |
| `transport_type` | Verkehrsmittel (Bus, S-Bahn, …) |

### Beispiel: Lovelace-Karte

```yaml
type: markdown
title: Nächste Abfahrten
content: >
  {% set deps = state_attr('sensor.vgn_abfahrten_weiden_jagerstrasse', 'departures') %}
  {% for d in deps %}
  **{{ d.line }}** → {{ d.direction }}
  ⏰ {{ as_timestamp(d.departure_time) | timestamp_custom('%H:%M') }}
  {%- if d.delay_minutes > 0 %} (+{{ d.delay_minutes }}){% endif %}
  {%- if d.realtime %} 🟢{% endif %}
  ---
  {% endfor %}
```

## Datenquelle

Die Integration nutzt die öffentlichen EFA-Endpunkte der DEFAS-BEG-Plattform:

```
https://mobile.defas-fgi.de/beg/XML_COORD_REQUEST   # Haltestellen per Koordinate
https://mobile.defas-fgi.de/beg/XML_DM_REQUEST      # Abfahrtsmonitor (Departure Monitor)
```

Es werden keine Zugangsdaten benötigt (`iot_class: cloud_polling`).

## Troubleshooting

- **Keine Haltestellen gefunden**: Koordinaten prüfen – außerhalb Bayerns liefert DEFAS keine Daten.
- **Debug-Logging aktivieren**:
  ```yaml
  logger:
    logs:
      custom_components.vgn_departures: debug
  ```

## Icon / Logo

Das Entity-Icon (`mdi:bus-clock`) wird über `icons.json` gesetzt. Für ein eigenes
**Integrations-Logo** in der Integrationsübersicht siehe Abschnitt „Icons" in der
übergeordneten Repo-Dokumentation (Brands-Repository von Home Assistant).

## Disclaimer

Inoffizielles Projekt. Keine Verbindung zu VGN, BEG oder DEFAS. Nutzung der
öffentlichen EFA-Schnittstelle auf eigene Verantwortung.
