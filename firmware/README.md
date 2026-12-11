# ESP32 cold chain node

This folder holds the firmware for one ESP32 board. The board reads the
storage temperature, the humidity, the pressure and the door state. It shows
the values on a small LCD. It sends one reading to the API every 5 minutes.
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
| 4.7 kΩ resistor | Pull-up for the DS18B20 data line |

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
5. Flash the board. Open the Serial Monitor at 115200 baud.
6. The board sends one reading at start, then one every 5 minutes. The LCD
   rotates four screens: storage temperature, humidity, ambient temperature,
   door state. The Devices page shows the firmware version and the last seen
   time.

## Test without a board

Send one reading with `curl`:

```bash
curl -X POST http://127.0.0.1:8000/api/device/readings \
  -H "Content-Type: application/json" \
  -H "X-Device-Key: cck_your_key_here" \
  -d '{"temperature_c":4.6,"humidity_pct":52.0,"door_open":false,"power_on":true,"battery_pct":null,"firmware_version":"1.0.0"}'
```

A `201` answer means the reading is stored. A `401` answer means the key is
wrong or revoked.

## Limits

- The server sets the reading time. A reading that waits in a retry gets the
  time it arrives.
- The board sends no reading when the DS18B20 temperature or the humidity is
  not valid. The Devices page then shows the device as offline after 30
  minutes.
- The board sends `battery_pct` as `null`. There is no battery sensor on the
  board.
- The key is a secret. Keep `config.h` out of Git.
