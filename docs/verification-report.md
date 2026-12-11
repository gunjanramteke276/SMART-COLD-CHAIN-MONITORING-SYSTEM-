# Hardware verification report

Date: 11 December 2026
Backend: `http://127.0.0.1:8000` (development)
Database: local MySQL, database `coldchain`

## Phase 5 — Real ESP32 readings on Live Monitoring

| Check | Result |
| :--- | :--- |
| Device `ESP32-ILR-ND-01` | `source_type HARDWARE`, firmware `1.0.0` |
| Container | `ILR-ND-01`, PHC `PHC-ND-01` |
| Readings stored | 17 hardware readings, `is_simulated = false` |
| Latest reading | 11 Dec 2026, 11:27:21, 27.56 °C, 52.56 % |
| Live page card | `CRITICAL`, `Online`, `Hardware reading`, sensor `ESP32-ILR-ND-01` |
| Stale rule | The board was 16 hours quiet, and the device showed `Offline` |
| Alerts raised | `TEMPERATURE_HIGH` CRITICAL and `DOOR_OPEN` WARNING for `ILR-ND-01` |

The reading is honest. The probe was in room air, so the value is above the
2–8 °C corridor and the card shows `CRITICAL`.

## Phase 6 — Temperature Forecast on real telemetry

Run: `POST /api/predictions/run?horizon_minutes=60` returned `201`.

| Container | Samples | Source | MAE | RMSE | Forecast |
| :--- | :--- | :--- | :--- | :--- | :--- |
| ILR-ND-01 | 17 | Hardware | 0.064 °C | 0.066 °C | 27.56 → 27.55 °C, range 27.25–27.85 °C |
| DF-ND-01 | 24 | Simulated | 0.579 °C | 0.717 °C | -19.67 → -19.92 °C |
| ILR-WR-01 | 24 | Simulated | 1.402 °C | 1.701 °C | 3.62 → 5.07 °C |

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
| Pages viewed | Login, Live Monitoring, Temperature Forecast, nurse dashboard |

## Open points

- The DS18B20 probe reads room air. Put the probe inside the refrigerator to
  get 2–8 °C values.
- The reed switch reads open all the time. Check the switch wiring to GPIO 27
  and GND.
- Battery level is not measured yet. The board runs firmware with the divider
  code (flashed 11 Dec 12:19). GPIO 34 reads 0.28 V, so the cell voltage works
  out at 0.56 V and the percent is `0.0`. A working divider gives about 2.0 V
  on the pin. Check the `BAT+` wire, the middle point of the two 100 kΩ
  resistors, and the common ground. The firmware now sends `null` instead of a
  false `0 %` when the value is outside 2.0–4.6 V. That change needs one more
  flash.
- The board sent no reading between 10 Dec 19:13 and 11 Dec 11:02. Check the
  power and the Wi-Fi of the board.
