# Smart Cold Chain Monitoring System for Vaccines

A Flask web application for a single vaccine cold storage unit. It shows live
temperature, humidity and door state from an ESP32, raises alerts, and keeps a
record of vaccine stock.

---

## Progress tracker

| Phase | Scope | Status |
| :--- | :--- | :--- |
| 0 | Inspection and report | Completed |
| 1 | Auth, users, PHCs (FastAPI + React) | Completed (MySQL run pending) |
| 2 | Database and core management | Completed |
| 3 | Nurse portal | Completed |
| 4 | Medical Officer portal and audit trail | Completed |
| 5 | Sensor data and monitoring | Completed |
| 6 | AI/ML prediction engine | Completed |
| 7 | Alerts, risk and precautionary actions | Completed |
| 8 | Reports and exports | Completed |
| 9 | Notifications and escalation | Completed |
| 10 | Users and access management | Completed |
| 11 | ESP32 hardware | Completed |

---

## Phase 7: Alerts, risk and precautionary actions

The alert engine is rule-based. It uses no machine learning and no generative
AI. Each new sensor reading is checked against fixed limits.

| Rule | Alert | Severity |
| :--- | :--- | :--- |
| Temperature above the safe band | `TEMPERATURE_HIGH` | WARNING, or CRITICAL when far above |
| Temperature below the safe band | `TEMPERATURE_LOW` | WARNING, or CRITICAL when far below |
| Door open | `DOOR_OPEN` | WARNING |
| No power | `POWER_LOSS` | CRITICAL |
| No data for 30 minutes | `SENSOR_OFFLINE` | WARNING |

The safe band is 2 °C to 8 °C for a refrigerator and -25 °C to -15 °C for a
deep freezer. When approved vaccine stock sits in the container, the band tightens
to the strictest stored vaccine range.

One alert stays open per container and type. A person must acknowledge it. Each
alert gets a fixed checklist of precautionary actions. Any user assigned to the
PHC can tick an action as done.

The risk score runs from 0 to 100. Open alerts, a temperature outside the band, an
open door, no power and a silent sensor add points. The reasons are shown on the
page. The score is not a prediction.

### Phase 7 API

- `GET /api/alerts` (filters: `phc_id`, `container_id`, `status`, `severity`)
- `GET /api/alerts/{id}`, `POST /api/alerts/{id}/acknowledge`
- `GET /api/alerts/{id}/actions`, `POST /api/actions/{id}/complete`
- `POST /api/alerts/evaluate` (Medical Officer only; writes the risk scores)
- `GET /api/risk`, `GET /api/risk/{container_id}`

Open `http://127.0.0.1:5173/alerts` to see the page. Both roles can use it.

---

## Phase 8: Reports and exports

A Medical Officer can build four reports for the assigned PHCs. Each report has a
preview on the page and can be downloaded as CSV or PDF. Every download writes an
`EXPORT_REPORT` entry to the audit trail, one entry per PHC in scope.

| Report | Content |
| :--- | :--- |
| `TEMPERATURE_COMPLIANCE` | Readings, min, max and average temperature, excursions and compliance per container |
| `INVENTORY_STOCK` | Approved stock by container and batch, with days to expiry and expiry status |
| `ALERT_SUMMARY` | Alerts in the period, with severity, status, who acknowledged and action progress |
| `AUDIT_TRAIL` | Recorded changes and exports for the assigned PHCs |

The default period is the last 30 days. The longest period is 366 days. All times
are UTC. A PHC outside your assignments is refused with `403`.

### Phase 8 API

- `GET /api/reports` (Medical Officer only)
- `GET /api/reports/{report_key}` (preview; filters: `phc_id`, `date_from`, `date_to`)
- `GET /api/reports/{report_key}/export?format=csv|pdf` (file download)

Open `http://127.0.0.1:5173/reports` to see the page.

---

## Phase 9: Notifications and escalation

Every message is in-app. No email or SMS account is needed. All text comes from
fixed templates in `backend/app/services/notifications.py`.

| Rule | Who gets the message | When |
| :--- | :--- | :--- |
| `ALERT_OPENED` | Nurses of the PHC | A new alert opens |
| `ALERT_REMINDER` | Nurses of the PHC | The alert is still open after 30 minutes |
| `ALERT_ESCALATION` | Medical Officers of the PHC | The alert is still open after 60 minutes |
| `DAILY_DIGEST` | The user who asks for it | On demand, one per user per day |

The escalation check runs after each new alert and after each alert evaluation.
A Medical Officer can also run it by hand. A message is never repeated: each one
has a dedupe key, and the database rejects a second copy.

The digest counts open alerts, critical alerts, high-risk containers and batches
that expire within 30 days, for the PHCs of the user.

### Phase 9 API

- `GET /api/notifications` (filters: `unread_only`, `limit`)
- `GET /api/notifications/unread-count`, `POST /api/notifications/read-all`
- `POST /api/notifications/{id}/read`
- `GET /api/notifications/digest`, `POST /api/notifications/digest`
- `POST /api/notifications/escalate` (Medical Officer only)

Open `http://127.0.0.1:5173/notifications` to see the page. Both roles can use it.

---

## Phase 10: Users and access management

A Medical Officer can add users, change their name and email, move them to
another PHC, stop an account and set a new temporary password. The API for
creating users already existed. This phase adds the change and reset routes and
the page.

| Rule | Result |
| :--- | :--- |
| Assign a PHC that is not yours | `403 PHC_FORBIDDEN` |
| Deactivate your own account | `400 CANNOT_DEACTIVATE_SELF` |
| Change your own PHC list | `400 CANNOT_CHANGE_OWN_PHCS` |
| Reset your own password here | `400 USE_CHANGE_PASSWORD` |
| Weak temporary password | `422 WEAK_PASSWORD` |

A password reset and a deactivation both end every open session of that user.
Each change writes a `USER_UPDATED` or `PASSWORD_RESET` entry to the audit trail.
The employee code and the role cannot change after creation.

### Phase 10 API

- `GET /api/users`, `POST /api/users`
- `PATCH /api/users/{id}` (fields: `full_name`, `email`, `is_active`, `phc_ids`)
- `POST /api/users/{id}/reset-password`

Open `http://127.0.0.1:5173/users` to see the page. Medical Officer only.

---

## Phase 11: ESP32 hardware

An ESP32 board cannot sign in like a person. It sends a device key in the
`X-Device-Key` header. The database keeps only a SHA-256 digest of that key.
The plain key is shown one time, when the Medical Officer makes it.

| Rule | Result |
| :--- | :--- |
| No key, wrong key or revoked key | `401 DEVICE_KEY_INVALID` |
| Nurse asks for a device key | `403 FORBIDDEN` |
| Revoke a device with no key | `409 NO_DEVICE_KEY` |
| Device quiet for more than 30 minutes | `is_online` becomes false |

A device reading goes through the same alert rules as a web reading. It is
stored with `is_simulated=false`. The server sets the reading time.

### Phase 11 API
- `POST /api/device/readings` (header `X-Device-Key`)
- `POST /api/device/heartbeat` (header `X-Device-Key`)
- `POST /api/sensors/devices/{id}/key` (Medical Officer, returns the key once)
- `DELETE /api/sensors/devices/{id}/key` (Medical Officer, revokes the key)

Open `http://127.0.0.1:5173/devices` to see the page. Medical Officer only.
The firmware, the wiring table and a `curl` test are in `firmware/`.

---

## Phase 1 stack (in progress)

Phase 1 adds a new API and web client next to the Flask app. The Flask app stays
on port 5000 until the new pages reach parity.

| Part | Stack | Port |
| :--- | :--- | :--- |
| API | FastAPI, SQLAlchemy, MySQL, Alembic | 8000 |
| Web client | React, TypeScript, Vite | 5173 |

### Run the API

1. Create the MySQL schema and user (MySQL 8):

   ```sql
   CREATE DATABASE coldchain CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'coldchain_user'@'localhost' IDENTIFIED BY 'change-me';
   GRANT ALL PRIVILEGES ON coldchain.* TO 'coldchain_user'@'localhost';
   ```

2. Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL`.
   Set `SECRET_KEY` to a long random value.

3. Install, migrate and seed:

   ```bash
   pip install -r backend/requirements.txt
   cd backend
   python -m alembic upgrade head
   python -m app.scripts.seed
   python -m uvicorn app.main:app --reload --port 8000
   ```

### Run the web client

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The Vite dev server proxies `/api` to port 8000.

### Phase 1 demo accounts

All use the temporary password `Coldchain#2026` and must change it at first
sign-in.

| Code | Role | Assigned PHCs |
| :--- | :--- | :--- |
| MO-1001 | Medical Officer | PHC-ND-01, PHC-WR-02 |
| NR-2001 | Nurse | PHC-ND-01 |
| NR-2002 | Nurse | PHC-WR-02 |

### Phase 1 API

- `POST /api/auth/login`, `/refresh`, `/logout`, `/change-password`
- `GET /api/auth/me`
- `GET /api/phcs`, `GET /api/phcs/{id}` (assigned PHCs only)
- `GET /api/users`, `POST /api/users` (Medical Officer only)
- `GET /api/health`

Backend tests:

```bash
cd backend
python -m pytest
```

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
backend/               Phase 1 FastAPI service, Alembic migrations, pytest tests
frontend/              Phase 1 React + TypeScript client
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
