# Hardware verification report

Date: 11 December 2026
Backend: `http://127.0.0.1:8000` (development)
Database: local MySQL, database `coldchain`

## Phase 5 — Real ESP32 readings on Live Monitoring

| Check | Result |
| :--- | :--- |
| Device `ESP32-ILR-ND-01` | `source_type HARDWARE`, firmware `1.0.0` |
| Container | `ILR-ND-01`, PHC `PHC-ND-01` |
| Readings stored | 43 hardware readings, `is_simulated = false` |
| Latest reading | 11 Dec 2026, 19:08:45 IST, 29.12 °C, 54.16 % |
| Live page card | `CRITICAL`, `Online`, `Hardware reading`, sensor `ESP32-ILR-ND-01` |
| Stale rule | The board was 16 hours quiet, and the device showed `Offline` |
| Alerts raised | `TEMPERATURE_HIGH` CRITICAL and `DOOR_OPEN` WARNING for `ILR-ND-01` |

The reading is honest. The probe was in room air, so the value is above the
2–8 °C corridor and the card shows `CRITICAL`.

### Battery power run

The board ran on the 18650 cell, with the USB cable removed, from 18:42 IST.
The LCD flickered at first, because the 5 V supply was too weak during each
Wi-Fi send. After the supply was fixed, the board sent three readings on the
5-minute rhythm with no USB cable:

| Time (IST) | Temperature | Humidity | Battery | Door |
| :--- | :--- | :--- | :--- | :--- |
| 18:58:59 | 29.50 °C | 54.17 % | `null` | closed |
| 19:03:40 | 29.12 °C | 54.44 % | `null` | closed |
| 19:08:45 | 29.12 °C | 54.16 % | `null` | closed |

The live card showed `Online` and `power_on = true` on all three readings.
This proves the board sends over Wi-Fi, and the backend stores the data, with
battery power only.

### Door sensor

The door sensor read closed from 18:58:59 to 19:23:40 IST on 11 December
(six readings). No new `DOOR_OPEN` alert was raised, because one alert of each
type stays open per container until a person acknowledges it.

The switch then read `door_open = true` again on three readings: 19:28:49,
19:33:40 and 19:38:40 IST. The board also stopped sending after that reading.
After a board restart at about 19:54 IST, the next two readings (19:54:27 and
19:59:24 IST, 29.12 and 29.06 °C) read `door_open = false` and the backend
stored them with `201`. So the closed reading comes back after a restart, and
the reed switch, its wire to GND and the 5 V supply still need a check. The
firmware door logic did not change: GPIO 27 uses `INPUT_PULLUP`, and a closed
door pulls the pin low.

## Phase 6 — Temperature Forecast on real telemetry

Latest run: `POST /api/predictions/run?horizon_minutes=60` returned `201` at
19:15:36 IST.

| Container | Samples | Source | MAE | RMSE | Forecast |
| :--- | :--- | :--- | :--- | :--- | :--- |
| ILR-ND-01 | 43 | Hardware | 0.914 °C | 1.162 °C | 29.00 → 28.57 °C, range 27.41–29.73 °C |
| DF-ND-01 | 24 | Simulated | 0.579 °C | 0.717 °C | -19.67 → -19.92 °C |
| ILR-WR-01 | 24 | Simulated | 1.402 °C | 1.701 °C | 3.62 → 5.07 °C |

The run came after the board moved to battery power, so the real-data forecast
is fresh. The numbers differ from the first run, because the probe now sits in
warmer room air and more readings arrived. A higher MAE here shows a harder
signal, not a regression in the code.

The method shows as `Trend model v1`. The page shows `Hardware` for
ILR-ND-01 and `Simulated` for the other two containers.

Fix made during the run: the device row keeps old simulated rows from before
the switch to hardware. The forecast now trains on the latest data-source
block only. Before the fix ILR-ND-01 trained on 36 mixed rows with MAE 4.18 °C.

## Phase 7 — Demo credentials

| Employee code | Password | Result |
| :--- | :--- | :--- |
| MO-1001 | `Coldchain#2026Mo` | Signs in, Medical Officer menu |
| NR-2001 | `Coldchain#2026Nr` | Signs in, nurse menu, PHC-ND-01 only |
| NR-2002 | `Coldchain#2026` | Signs in, asks for a password change |

The login page now shows the exact password for the two demo accounts.

## Phase 8 — End-to-end check

| Check | Result |
| :--- | :--- |
| `GET /api/health` | `200`, database `ok` |
| `pytest -q` in `backend` | 64 passed |
| `npm run build` in `frontend` | Passed |
| API sweep, 11 Dec 19:40 IST | 40 of 40 checks passed. Roles, PHC scope and forecast run included. |
| Pages viewed | Login, Live Monitoring, Temperature Forecast, nurse dashboard |

## Open points

- The DS18B20 probe reads room air. Put the probe inside the refrigerator to
  get 2–8 °C values.
- Door sensor: it read closed at 18:58 to 19:23 IST, read open again at 19:28
to 19:38 IST, and read closed again after the board restart at 19:54 IST.
Check the reed switch, its wire and the 5 V supply. Old `DOOR_OPEN` alerts stay
open in the list until a person acknowledges them. Acknowledge them before a
demo.
- LCD showed random characters once. A board restart cleared it. The firmware
  sets the LCD up only in `setup()`, so a weak 5 V rail during a Wi-Fi send can
  leave the LCD with no correct settings until the next restart. Use a 5 V
  supply of 1 A or more.
- Battery level is not measured on this build. GPIO 34 is not connected to
  anything, so the pin floats near 0.3 V. The code sees a value outside
  2.0–4.6 V and stores `null`. Two 100 kΩ resistors from `BAT+` to GPIO 34 to
  GND would fix it. We decided not to add that divider, because the hardware
  is fixed. The battery percent stays `null`. The Live Monitoring card of a
  hardware device now has a Battery line. It shows
  "not measured on this build" when the percent is `null`, so nobody reads
  the missing value as an empty battery. Simulated containers have no
  Battery line. Battery power itself is proven by the three readings in
  Phase 5.
- The board sent no reading between 10 Dec 19:13 and 11 Dec 11:02. Check the
  power and the Wi-Fi of the board.
