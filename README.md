# Smart Cold Chain Monitoring System for Vaccines

A Flask web application for a single vaccine cold storage unit. It shows live
temperature, humidity and door state from an ESP32, raises alerts, and keeps a
record of vaccine stock.

---

## Hardware

| Component | Sensor / Module | Function |
| :--- | :--- | :--- |
| Microcontroller | ESP32-WROOM-32 | Sends readings over Wi-Fi with HTTP POST |
| Temperature | DS18B20 | Chamber temperature (safe range 2.0 °C to 8.0 °C) |
| Humidity | AHT20 | Relative humidity (0 % to 100 % RH) |
| Pressure (optional) | BMP280 | Barometric pressure in hPa, can be switched off |
| Real-time clock | DS3231 | Accurate date and time |
| Door sensor | Magnetic reed switch | Lid open or closed |
| LCD | 16x2 I2C | Line 1: temperature and humidity, line 2: status |
| Buzzer | Active buzzer | Sounds on high temperature, low temperature or open door |
| Battery sensing | Voltage divider | Disabled until the circuit is built and tested |

---

## Pages

1. **Login (`/login`)** - operator sign-in with demo chips.
2. **Dashboard (`/dashboard`)** - current readings, simple temperature chart,
   recent readings, alert summary, risk assessment, trend forecast, LCD preview.
3. **Sensor monitoring (`/sensors`)** - per-sensor diagnostics, pressure toggle,
   recent packet log.
4. **Alerts (`/alerts`)** - excursion and door events, acknowledge workflow.
5. **Device status (`/device-status`)** - ESP32 connection, pinout table and
   Arduino POST example.
6. **Vaccine management (`/vaccines`)** - products, storage rules and batches.
7. **Refrigerators (`/refrigerators`)** - units, temperature targets and
   vaccine assignment.
8. **Reports (`/reports`)** - preview and export of temperature, alert and
   vaccine data as CSV or PDF.

---

## How to run

```bash
pip install -r requirements.txt
cp .env.example .env      # then edit the values if needed
python app.py
```

Open `http://127.0.0.1:5000`.

Demo logins (all use the password `password123`):

- `operator_anita`
- `phc_staff_rajesh`
- `health_admin`

The database file `coldchain_orm.db` is created on first start, together with
demo facilities, users, one refrigerator, one ESP32 device, three vaccines, two
batches, telemetry history and two alerts.

---

## Sensor data

Two sources write readings, and both use the same ingest path
(`TelemetryService.ingest`), so alerts and excursions work the same way.

1. **ESP32** - POST JSON to `/api/esp32/telemetry`:

   ```json
   {
     "temperature": 4.50,
     "humidity": 58.2,
     "pressure": 1013.25,
     "door_status": "Closed",
     "rtc_timestamp": "2026-12-09 10:30:00"
   }
   ```

   The answer contains `buzzer_command`, `lcd_line1` and `lcd_line2`.

2. **Simulated feed** - set `MOCK_TELEMETRY_ENABLED=1` in `.env` to write one
   simulated reading every `MOCK_TELEMETRY_INTERVAL_SECONDS` seconds. The
   sidebar buttons ("Next (Safe)", "Temp > 8 °C", "Temp < 2 °C", "Door Open")
   add one reading on demand.

A device counts as live when its last heartbeat is younger than
`ESP32_HEARTBEAT_TIMEOUT_SEC` (20 seconds by default).

---

## API overview

| Endpoint | Purpose |
| :--- | :--- |
| `GET /api/telemetry/live` | Latest reading, history, alerts, risk, hardware state |
| `GET /api/telemetry/history?range=24h\|7d\|30d` | Chart data and min/avg/max |
| `POST /api/telemetry/simulate-step` | Add one simulated reading |
| `POST /api/hardware/toggle-bmp280` | Enable or disable the pressure sensor |
| `POST /api/esp32/telemetry` | Device ingest (optional `X-API-Key`) |
| `GET /api/alerts` | Alert list with filters |
| `POST /api/alerts/acknowledge/<id>` | Acknowledge one alert |
| `POST /api/alerts/clear-all` | Acknowledge all alerts |
| `GET/POST/PUT/DELETE /api/refrigerators` | Refrigerator CRUD |
| `GET /api/refrigerators/<id>/details` | Unit details, devices, batches, alerts |
| `GET/POST/PUT/DELETE /api/vaccines` | Vaccine catalog CRUD |
| `GET/POST/PUT/DELETE /api/storage-rules` | Vaccine temperature rules |
| `GET/POST/PUT/DELETE /api/vaccine-batches` | Batch inventory |
| `GET/POST/PUT/DELETE /api/facilities` | Facility CRUD |
| `GET/POST/PUT/DELETE /api/devices` | Device CRUD |
| `GET /api/reports/preview` | Report rows for the page |
| `GET /api/reports/export` | CSV or PDF download |
| `GET /api/audit-logs` | Login, edits and exports |

All endpoints except `/api/esp32/telemetry` need a logged-in session.

---

## Project layout

```
app.py                 application factory, error handlers
config.py              environment settings
extensions.py          SQLAlchemy instance
database/              models, seed data, init_db
services/              telemetry, alerts, risk, reports, CRUD, simulator
blueprints/            auth, views, telemetry API, alerts API, resources API, reports API
templates/             Jinja pages
static/                CSS and JavaScript
tests/                 backend tests (python -m unittest discover -s tests)
```

---

## Risk assessment

The dashboard risk score is rule-based, not machine learning. It adds points for
temperature outside the safe range, a small temperature margin, an open door,
humidity outside limits, a missing device heartbeat and an open excursion. The
forecast is a straight-line projection of the last 20 readings. The panel labels
say "Risk assessment" and "Trend forecast" for this reason.

---

## Tests

```bash
python -m unittest discover -s tests
```

The tests use an in-memory database and do not touch the real data file.
