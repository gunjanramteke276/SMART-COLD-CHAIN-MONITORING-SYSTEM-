# Smart Cold Chain Monitoring System for Vaccines

A clean, responsive healthcare IoT monitoring website built specifically around your target microcontroller and sensor suite.

---

## 🛠️ Supported Hardware Architecture

| Component | Sensor / Module | Function & Range |
| :--- | :--- | :--- |
| **Microcontroller** | ESP32-WROOM-32 | Central hardware controller (Wi-Fi HTTP POST) |
| **Temperature** | DS18B20 | Internal cold box vaccine temperature (Safe corridor: $2.0^\circ\text{C}$ to $8.0^\circ\text{C}$) |
| **Humidity** | AHT20 | Relative storage humidity percentage ($0\%$ to $100\%$ RH) |
| **Pressure (Optional)**| BMP280 | Barometric pressure in hPa (can be disabled via UI/API) |
| **Real-Time Clock** | DS3231 RTC | Accurate date and timekeeper |
| **Door Sensor** | Magnetic Reed Switch | Detects lid open/closed state |
| **LCD Screen** | 16×2 LCD (I2C) | Displays Line 1 (Temp & Humidity) and Line 2 (Status) |
| **Buzzer** | Active Buzzer | Sounds alarm on Temp $>8^\circ\text{C}$, Temp $<2^\circ\text{C}$, or Door Open |
| **Battery Sensing** | Voltage Divider | *Kept disabled until physical circuit is added & tested* |

---

## 🚫 Features Completely Removed
- AI temperature prediction
- Predictive failure analysis
- Spoilage risk prediction
- Remaining shelf-life estimation
- GPS tracking
- SMS notifications
- Email notifications
- Multiple storage unit monitoring
- Power failure detection
- Advanced analytics

---

## 🌐 Website Pages (5 Required Pages)

1. **Login (`/login`)**: Simple operator authentication with demo login chips.
2. **Main Dashboard (`/dashboard`)**:
   - Current temperature (Safe, High Temperature, or Low Temperature status)
   - Humidity percentage
   - Optional barometric pressure
   - Door status & notifications
   - DS3231 RTC date and time display
   - 16×2 LCD real-time screen preview
   - Simple temperature monitoring graph
   - Active hardware alerts
3. **Sensor Monitoring (`/sensors`)**: Dedicated hardware diagnostics for DS18B20, AHT20, BMP280, DS3231 RTC, and Door Sensor, with toggle controls.
4. **Alerts (`/alerts`)**: Excursion and door-open events with auditory buzzer indications and acknowledgment workflow.
5. **Device Status (`/device-status`)**: Hardware pinout diagram, ESP32 connection heartbeat, and Arduino HTTP POST integration code.

---

## 🚀 How to Run the Application

1. **Install Requirements**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Start the Flask Server**:
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000/` in your browser.

3. **Login**:
   - Username: `operator_anita`
   - Password: `password123`
   *(Or click any of the one-click demo login chips).*

4. **ESP32 Ingestion Endpoint**:
   Your ESP32 can send sensor readings via HTTP POST to:
   `http://<YOUR_IP>:5000/api/esp32/telemetry`
   ```json
   {
     "temperature": 4.50,
     "humidity": 58.2,
     "pressure": 1013.25,
     "door_status": "Closed",
     "rtc_timestamp": "2026-11-18 23:30:00"
   }
   ```
   *When no ESP32 is sending data, the website operates seamlessly with clearly labeled simulated sensors.*

## Mock Telemetry Service

In development, a background mock provider writes a sensor reading to the existing telemetry table every 5 seconds. It generates slowly varying temperature, humidity, pressure, battery voltage, and door state values. The poller pauses while the ESP32 heartbeat is live. Set `MOCK_TELEMETRY_ENABLED=0` to disable it, or set `MOCK_TELEMETRY_INTERVAL_SECONDS` to change the interval.

Mock and hardware readings both pass through `TelemetryService.ingest_telemetry`, which applies the existing validation, alert, and excursion rules. To replace the mock source, provide another implementation of the `TelemetryProvider` interface in `services/mock_telemetry.py` and set `MOCK_TELEMETRY_PROVIDER_FACTORY` in app configuration. For the existing push-based ESP32 integration, disable the poller and post to `/api/esp32/telemetry`.
