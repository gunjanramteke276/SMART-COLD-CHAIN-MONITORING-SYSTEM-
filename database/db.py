import sqlite3
import os
from datetime import datetime, timedelta
import random

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_FILE = os.path.join(BASE_DIR, '..', 'coldchain.db')

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Users Table (Simple Authentication & Operators)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL,
            facility TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Hardware Telemetry Log (Restricted strictly to target hardware specs)
    # DS18B20: temperature (°C)
    # AHT20: humidity (%)
    # BMP280: pressure (hPa) [optional]
    # Door Sensor: door_status ('Closed' / 'Open')
    # DS3231: rtc_timestamp (formatted date & time string from RTC)
    # Buzzer: buzzer_active (0 or 1)
    # Battery: battery_voltage (stored as NULL or REAL, disabled flag)
    # DataSource: 'SIMULATED' or 'ESP32_HARDWARE'
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS telemetry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            rtc_timestamp TEXT NOT NULL,
            temperature REAL NOT NULL,
            humidity REAL NOT NULL,
            pressure REAL,
            pressure_enabled INTEGER DEFAULT 1,
            door_status TEXT NOT NULL,
            buzzer_active INTEGER DEFAULT 0,
            temp_status TEXT NOT NULL, -- 'Safe', 'High Temperature', 'Low Temperature'
            battery_voltage REAL DEFAULT NULL,
            battery_enabled INTEGER DEFAULT 0,
            data_source TEXT DEFAULT 'SIMULATED' -- 'SIMULATED' or 'ESP32_HARDWARE'
        )
    ''')

    # Hardware Alert Log
    # Types: 'HIGH_TEMP', 'LOW_TEMP', 'DOOR_OPEN'
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_type TEXT NOT NULL, -- 'HIGH_TEMP', 'LOW_TEMP', 'DOOR_OPEN'
            severity TEXT NOT NULL,   -- 'Critical', 'Warning', 'Info'
            message TEXT NOT NULL,
            temperature_at_trigger REAL,
            buzzer_triggered INTEGER DEFAULT 1,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            rtc_timestamp TEXT,
            acknowledged INTEGER DEFAULT 0
        )
    ''')

    # Hardware System Configuration / Settings Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS hardware_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    ''')

    conn.commit()
    seed_initial_data(conn)
    conn.close()

def seed_initial_data(conn):
    cursor = conn.cursor()

    # Hardware Config defaults (BMP280 optional toggle, Battery status toggle, LCD line cache)
    cursor.execute("SELECT COUNT(*) FROM hardware_config")
    if cursor.fetchone()[0] == 0:
        configs = [
            ('bmp280_enabled', '1'),         # 1 = Enabled, 0 = Disabled
            ('battery_enabled', '0'),        # Disabled until voltage sensing circuit is added
            ('device_name', 'ESP32 Smart Cold Chain Unit'),
            ('device_firmware', 'v1.4.0-esp32-core'),
            ('last_esp32_heartbeat', ''),
            ('esp32_connected', '0')         # 0 = Simulated fallback, 1 = ESP32 live
        ]
        cursor.executemany("INSERT INTO hardware_config (key, value) VALUES (?, ?)", configs)

    # Seed users if empty
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        users = [
            ('operator_anita', 'anita@coldchain.local', 'password123', 'Anita Sharma', 'Cold Chain Handler', 'Sub-Centre Clinic'),
            ('phc_staff_rajesh', 'rajesh@coldchain.local', 'password123', 'Dr. Rajesh Patel', 'Medical Officer', 'Primary Health Centre'),
            ('health_admin', 'admin@coldchain.local', 'password123', 'Dr. Sunita Rao', 'Health Authority', 'District Health Depot')
        ]
        cursor.executemany('''
            INSERT INTO users (username, email, password, full_name, role, facility)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', users)

    # Seed initial telemetry history for the single cold storage unit
    cursor.execute("SELECT COUNT(*) FROM telemetry")
    if cursor.fetchone()[0] == 0:
        now = datetime.now()
        base_temp = 4.5
        readings = []

        for i in range(30, -1, -2):
            t = now - timedelta(minutes=i)
            rtc_str = t.strftime('%Y-%m-%d %H:%M:%S')
            temp = round(base_temp + random.uniform(-0.5, 0.7), 2)
            humidity = round(58.0 + random.uniform(-2.5, 2.5), 1)
            pressure = round(1013.25 + random.uniform(-1.5, 1.5), 1)
            door = 'Closed'
            buzzer = 0
            temp_status = 'Safe'

            readings.append((
                t.strftime('%Y-%m-%d %H:%M:%S'), rtc_str, temp, humidity, pressure,
                1, door, buzzer, temp_status, None, 0, 'SIMULATED'
            ))

        cursor.executemany('''
            INSERT INTO telemetry (
                timestamp, rtc_timestamp, temperature, humidity, pressure,
                pressure_enabled, door_status, buzzer_active, temp_status,
                battery_voltage, battery_enabled, data_source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', readings)

        # Seed sample hardware alert history
        sample_alerts = [
            ('DOOR_OPEN', 'Warning', 'Storage lid opened. Door sensor active.', 5.4, 1, (now - timedelta(minutes=18)).strftime('%Y-%m-%d %H:%M:%S'), (now - timedelta(minutes=18)).strftime('%Y-%m-%d %H:%M:%S'), 1),
            ('HIGH_TEMP', 'Critical', 'DS18B20 Excursion: Temperature breached 8.0°C threshold (8.2°C). Buzzer triggered.', 8.2, 1, (now - timedelta(hours=2)).strftime('%Y-%m-%d %H:%M:%S'), (now - timedelta(hours=2)).strftime('%Y-%m-%d %H:%M:%S'), 1)
        ]
        cursor.executemany('''
            INSERT INTO alerts (alert_type, severity, message, temperature_at_trigger, buzzer_triggered, timestamp, rtc_timestamp, acknowledged)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', sample_alerts)

    conn.commit()

if __name__ == '__main__':
    init_db()
    print("Database re-initialized for exact hardware scope.")
