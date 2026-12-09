# ESP32 cold chain node

This folder holds the firmware for one ESP32 board. The board reads the
temperature, the humidity, the door state and the battery level. It sends one
reading to the API every 5 minutes, then it sleeps.

## Parts

| Part | Use |
| :--- | :--- |
| ESP32 DevKit (WROOM-32) | Board with Wi-Fi |
| DS18B20 waterproof probe | Fridge temperature |
| DHT22 (AM2302) | Humidity |
| Reed switch + magnet | Door open or closed |
| 2 × 100 kΩ resistor | Battery voltage divider |
| 4.7 kΩ resistor | Pull-up for the DS18B20 data line |

## Wiring

| Signal | ESP32 pin | Note |
| :--- | :--- | :--- |
| DS18B20 data | GPIO 4 | 4.7 kΩ from data to 3.3 V |
| DS18B20 power | 3.3 V / GND | |
| DHT22 data | GPIO 15 | 10 kΩ from data to 3.3 V |
| DHT22 power | 3.3 V / GND | |
| Reed switch | GPIO 27 to GND | `INPUT_PULLUP`. Closed door pulls the pin low |
| Battery sense | GPIO 34 | Divider from battery + to GND |

The battery divider must not go above 3.3 V on GPIO 34. Use two equal
resistors for a 2S pack, or a larger ratio for a higher voltage.

## Libraries

Install these in the Arduino IDE with **Library Manager**:

- OneWire (Paul Stoffregen)
- DallasTemperature (Miles Burton)
- DHT sensor library (Adafruit)
- Adafruit Unified Sensor

Board: **ESP32 Dev Module**.

## Steps

1. Add a container and a sensor device on the web app. Set the source to
   `HARDWARE`.
2. Open **Devices** in the web app and press **Issue key**. Copy the key now.
3. Copy `config.example.h` to `config.h`.
4. Set the Wi-Fi name, the Wi-Fi password, the API address and the key.
   Use the computer IP address, for example `http://192.168.1.20:8000/api`.
5. Flash the board. Open the Serial Monitor at 115200 baud.
6. The board sends one reading, then sleeps. The Devices page shows the
   firmware version and the last seen time.

## Test without a board

Send one reading with `curl`:

```bash
curl -X POST http://127.0.0.1:8000/api/device/readings \
  -H "Content-Type: application/json" \
  -H "X-Device-Key: cck_your_key_here" \
  -d '{"temperature_c":4.6,"humidity_pct":52.0,"door_open":false,"power_on":true,"battery_pct":91.0,"firmware_version":"1.0.0"}'
```

A `201` answer means the reading is stored. A `401` answer means the key is
wrong or revoked.

## Limits

- The server sets the reading time. A reading that waits in a retry gets the
  time it arrives.
- The board sends no reading when a sensor read fails. The Devices page then
  shows the device as offline after 30 minutes.
- The key is a secret. Keep `config.h` out of Git.
