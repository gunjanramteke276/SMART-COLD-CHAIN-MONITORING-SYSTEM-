"""
Hardware Telemetry Simulator & ESP32 Integration Manager
Restricted strictly to project hardware sensors:
- DS18B20: Temperature (°C), Safe Range 2°C – 8°C
- AHT20: Relative Humidity (%)
- BMP280: Barometric Pressure (hPa) [Optional/Toggleable]
- DS3231: Real-Time Clock (Date & Time)
- Door Sensor: Reed Switch / Magnetic Switch ('Closed' / 'Open')
- Buzzer: Active indicator for High Temp (>8°C), Low Temp (<2°C), or Door Open
- 16x2 LCD: Formats Line 1 and Line 2 for physical LCD display emulation
- Battery Sensing Circuit: Disabled until physical circuit is wired and tested
"""
import random
from datetime import datetime
from database.db import get_db_connection

class HardwareManager:
    def __init__(self):
        pass

    def get_config(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM hardware_config")
        configs = {row['key']: row['value'] for row in cursor.fetchall()}
        conn.close()
        return configs

    def set_config(self, key, value):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO hardware_config (key, value) VALUES (?, ?)", (key, str(value)))
        conn.commit()
        conn.close()

    def generate_simulated_packet(self, door_override=None, temp_scenario="normal"):
        """
        Generates simulated readings clearly tagged as 'SIMULATED'.
        Mimics physical DS18B20, AHT20, BMP280, DS3231 RTC, and Door Sensor.
        """
        conn = get_db_connection()
        cursor = conn.cursor()

        # Fetch last recorded reading for continuity
        cursor.execute("SELECT temperature, humidity, pressure, door_status FROM telemetry ORDER BY id DESC LIMIT 1")
        last = cursor.fetchone()
        conn.close()

        configs = self.get_config()
        bmp280_enabled = (configs.get('bmp280_enabled', '1') == '1')
        battery_enabled = (configs.get('battery_enabled', '0') == '1')

        last_temp = last['temperature'] if last else 4.5
        last_humidity = last['humidity'] if last else 58.0
        last_pressure = last['pressure'] if (last and last['pressure']) else 1013.2

        # Temperature simulation based on scenarios
        if temp_scenario == "high":
            temp = round(last_temp + random.uniform(0.5, 1.2), 2)
        elif temp_scenario == "low":
            temp = round(last_temp - random.uniform(0.5, 1.2), 2)
        else:
            temp = round(last_temp + random.uniform(-0.15, 0.20), 2)

        # Bound simulation safely between -5°C and 25°C
        temp = max(-5.0, min(25.0, temp))

        # Humidity simulation (AHT20)
        humidity = round(max(30.0, min(95.0, last_humidity + random.uniform(-0.8, 0.8))), 1)

        # Barometric pressure (BMP280 optional)
        pressure = round(last_pressure + random.uniform(-0.3, 0.3), 1) if bmp280_enabled else None

        # Door Sensor
        if door_override is not None:
            door_status = "Open" if door_override else "Closed"
        else:
            door_status = "Closed"

        # DS3231 RTC timestamp
        rtc_timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Status determination according to requirements
        if temp > 8.0:
            temp_status = "High Temperature"
        elif temp < 2.0:
            temp_status = "Low Temperature"
        else:
            temp_status = "Safe"

        # Buzzer activates if Temp > 8°C, Temp < 2°C, or Door Open
        buzzer_active = 1 if (temp > 8.0 or temp < 2.0 or door_status == "Open") else 0

        packet = {
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "rtc_timestamp": rtc_timestamp,
            "temperature": temp,
            "humidity": humidity,
            "pressure": pressure,
            "pressure_enabled": 1 if bmp280_enabled else 0,
            "door_status": door_status,
            "buzzer_active": buzzer_active,
            "temp_status": temp_status,
            "battery_voltage": None,       # Kept disabled per specification
            "battery_enabled": 1 if battery_enabled else 0,
            "data_source": "SIMULATED"
        }

        self.save_packet(packet)
        self.evaluate_alerts(packet)
        return packet

    def save_packet(self, p):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO telemetry (
                timestamp, rtc_timestamp, temperature, humidity, pressure,
                pressure_enabled, door_status, buzzer_active, temp_status,
                battery_voltage, battery_enabled, data_source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            p['timestamp'], p['rtc_timestamp'], p['temperature'], p['humidity'],
            p['pressure'], p['pressure_enabled'], p['door_status'], p['buzzer_active'],
            p['temp_status'], p['battery_voltage'], p['battery_enabled'], p['data_source']
        ))
        conn.commit()
        conn.close()

    def evaluate_alerts(self, p):
        conn = get_db_connection()
        cursor = conn.cursor()
        alerts = []

        if p['temperature'] > 8.0:
            alerts.append((
                'HIGH_TEMP', 'Critical',
                f"High Temperature Alert: DS18B20 read {p['temperature']}°C (Exceeds 8.0°C). Buzzer Triggered.",
                p['temperature'], 1, p['timestamp'], p['rtc_timestamp'], 0
            ))
        elif p['temperature'] < 2.0:
            alerts.append((
                'LOW_TEMP', 'Critical',
                f"Low Temperature Alert: DS18B20 read {p['temperature']}°C (Below 2.0°C). Buzzer Triggered.",
                p['temperature'], 1, p['timestamp'], p['rtc_timestamp'], 0
            ))

        if p['door_status'] == 'Open':
            alerts.append((
                'DOOR_OPEN', 'Warning',
                f"Door Sensor Alert: Cold storage door opened at {p['rtc_timestamp']}. Buzzer Triggered.",
                p['temperature'], 1, p['timestamp'], p['rtc_timestamp'], 0
            ))

        for a in alerts:
            cursor.execute('''
                INSERT INTO alerts (alert_type, severity, message, temperature_at_trigger, buzzer_triggered, timestamp, rtc_timestamp, acknowledged)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', a)

        conn.commit()
        conn.close()

    def generate_lcd_preview(self, latest):
        """
        Emulates standard 16x2 HD44780 LCD screen output:
        Line 1: 'T: 4.5C  H: 58%' (16 chars)
        Line 2: 'ST:SAFE  DR:CLS ' or 'BUZZER ACTIVE!  '
        """
        if not latest:
            return {"line1": "COLD CHAIN INIT ", "line2": "WAITING SENSORS "}

        t_str = f"T:{latest['temperature']:.1f}C"
        h_str = f"H:{int(latest['humidity'])}%"
        line1 = f"{t_str:<8} {h_str:>7}"[:16]

        if latest['buzzer_active'] == 1:
            if latest['door_status'] == 'Open':
                line2 = "ALRT: DOOR OPEN!"[:16]
            elif latest['temperature'] > 8.0:
                line2 = "ALRT: HI TEMP!  "[:16]
            else:
                line2 = "ALRT: LOW TEMP! "[:16]
        else:
            door_short = "CLS" if latest['door_status'] == 'Closed' else "OPN"
            line2 = f"ST:SAFE  DR:{door_short} "[:16]

        return {"line1": line1, "line2": line2}

hardware_manager = HardwareManager()
