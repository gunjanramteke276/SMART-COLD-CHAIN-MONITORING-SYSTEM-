# ESP32 cold chain node

This folder holds the firmware for one ESP32 board. The board reads the
storage temperature, the humidity, the pressure and the door state. It shows
the values on a small LCD. It sends one reading to the API every 30 seconds.
The board stays awake between readings.

## Parts

| Part | Use |
| :--- | :--- |
| ESP32 DevKit (WROOM-32) | Board with Wi-Fi |
| DS18B20 waterproof probe | Storage temperature |
| AHT20 | Humidity |
| BME280 | Pressure |
| 16x2 LCD with I2C backpack | Local status display |
| Reed switch + magnet | Door open or closed |
| Active buzzer, 3.3 V | Alarm beep |
| 4.7 kΩ resistor | Pull-up for the DS18B20 data line |
| 2 × 100 kΩ resistor | Battery level divider |
| Protected 18650 cell + TP4056 + 5 V boost | Battery power |

## Wiring

| Signal | ESP32 pin | Note |
| :--- | :--- | :--- |
| DS18B20 data | GPIO 4 | 4.7 kΩ from data to 3.3 V |
| DS18B20 power | 3.3 V / GND | |
| AHT20 SDA | GPIO 21 | Shared I2C bus |
| AHT20 SCL | GPIO 22 | Shared I2C bus |
| AHT20 power | 3.3 V / GND | |
| BME280 SDA | GPIO 21 | Shared I2C bus |
| BME280 SCL | GPIO 22 | Shared I2C bus |
| BME280 power | 3.3 V / GND | The code tries 0x76, then 0x77 |
| LCD SDA | GPIO 21 | Address 0x27 |
| LCD SCL | GPIO 22 | Address 0x27 |
| Reed switch | GPIO 27 to GND | `INPUT_PULLUP`. A closed door pulls the pin low |
| Buzzer `+` | GPIO 25 | Active buzzer, 3.3 V. About 20–30 mA |
| Buzzer `-` | GND | |
| Battery level | GPIO 34 | `BAT+` → 100 kΩ → GPIO 34 → 100 kΩ → GND |
| Board power | `VIN` / `5V` and GND | 5 V from the boost module, 1 A or more |

## Libraries

Install these in the Arduino IDE with **Library Manager**:

- OneWire (Paul Stoffregen)
- DallasTemperature (Miles Burton)
- Adafruit Unified Sensor
- Adafruit BME280 Library
- Adafruit AHTX0
- LiquidCrystal I2C (Frank de Brabander)

Board: **ESP32 Dev Module**.

## Steps

1. Add a container and a sensor device on the web app. Set the source to
   `HARDWARE`.
2. Open **Devices** in the web app and press **Issue key**. Copy the key now.
3. Copy `config.example.h` to `config.h`.
4. Set the Wi-Fi name, the Wi-Fi password, the API address and the key.
   Use the computer IP address, for example `http://192.168.1.20:8000/api`.
   Set `BATTERY_DIVIDER_RATIO` to `2.0` for two equal resistors.
5. Flash the board. Open the Serial Monitor at 115200 baud.
6. The board sends one reading at start, then one every 30 seconds. The LCD
   rotates four screens: storage temperature, humidity, ambient temperature,
   door state. The Devices page shows the firmware version and the last seen
   time.
7. The buzzer gives one short beep at start. It beeps again while the alarm is
   on: the door is open, or the storage temperature is below 2 °C or above
   8 °C. The beep is 150 ms on and 1850 ms off. The Serial Monitor prints
   `Alarm: ON` or `Alarm: OFF`.

## Test without a board

Send one reading with `curl`:

```bash
curl -X POST http://127.0.0.1:8000/api/device/readings \
  -H "Content-Type: application/json" \
  -H "X-Device-Key: cck_your_key_here" \
  -d '{"temperature_c":4.6,"humidity_pct":52.0,"door_open":false,"power_on":true,"battery_pct":87.0,"firmware_version":"1.0.0"}'
```

A `201` answer means the reading is stored. A `401` answer means the key is
wrong or revoked.

## Limits

- The server sets the reading time. A reading that waits in a retry gets the
  time it arrives.
- The board sends no reading when the DS18B20 temperature or the humidity is
  not valid. The Devices page then shows the device as offline after 30
  minutes.
- The board sends `battery_pct` from the divider on GPIO 34. It sends `null`
  when the cell voltage works out below 2.0 V or above 4.6 V. That means a
  loose wire, no divider, or a divider on the boost output, not a battery
  level. The percent is a rough Li-ion estimate: 3.30 V is 0 % and 4.20 V is
  100 %.
- The 5-minute loop never sleeps and the LCD backlight stays on. On a battery,
  expect about half a day from a 2500 mAh cell. Measure the time until the last
  send, and do not quote a longer run time.
- The buzzer uses GPIO 25. A small active buzzer is safe on this pin. A loud
  buzzer needs more current than the pin can give. Then add a 2N2222
  transistor: GPIO 25 → 1 kΩ → base, emitter → GND, buzzer `-` → collector,
  buzzer `+` → 3.3 V.
- The board has no real-time clock. The alarm works from the local sensor
  values only. The web app keeps the full alert history.
- The alarm stays on while the box is warm. A box with only the probe at room
  temperature beeps all the time. That is correct, not a fault.
- The key is a secret. Keep `config.h` out of Git.
