"""
Smart Cold Chain Monitoring System
Flask Application Controller and Hardware Gateway
Restricted to specified project hardware:
- DS18B20 (Temperature)
- AHT20 (Humidity)
- BMP280 (Pressure - Optional/Toggleable)
- DS3231 (RTC Date and Time)
- Door Sensor (Open/Closed)
- 16x2 LCD (Real-time hardware display preview)
- Buzzer (Threshold & Door audio alert trigger)
- Battery Sensing Circuit (Explicitly disabled pending circuit hookup)
"""
import os
from functools import wraps
from datetime import datetime

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, jsonify, flash
)

from database.db import get_db_connection, init_db
from simulation.iot_simulator import hardware_manager

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'coldchain-hardware-key-2026')

# Initialize SQLite database
init_db()

# -------------------------------------------------------------
# Authentication Helpers
# -------------------------------------------------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.context_processor
def inject_global_data():
    configs = hardware_manager.get_config()
    return {
        'logged_user': session.get('full_name'),
        'user_role': session.get('role'),
        'user_facility': session.get('facility'),
        'bmp280_enabled': configs.get('bmp280_enabled', '1') == '1',
        'battery_enabled': False, # Explicitly disabled until hardware circuit is tested
        'current_system_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }

# -------------------------------------------------------------
# Website Pages (5 Required Pages)
# -------------------------------------------------------------

@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE (username = ? OR email = ?) LIMIT 1",
            (identifier, identifier)
        )
        user = cursor.fetchone()
        conn.close()

        if user and user['password'] == password:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['full_name'] = user['full_name']
            session['role'] = user['role']
            session['facility'] = user['facility']
            flash(f"Welcome back, {user['full_name']}!", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid operator credentials. Please check your username and password.", "danger")

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    """Main Dashboard: Temp, Humidity, Optional Pressure, Door, RTC Date/Time, LCD, Active Alerts, Simple History."""
    return render_template('dashboard.html')

@app.route('/sensors')
@login_required
def sensors():
    """Sensor Monitoring Page: Dedicated sensor diagnostics (DS18B20, AHT20, BMP280, DS3231, Door, Battery)."""
    return render_template('sensors.html')

@app.route('/alerts')
@login_required
def alerts():
    """Alerts Page: Temperature breaches (>8°C, <2°C), Door open alerts, Buzzer activity."""
    return render_template('alerts.html')

@app.route('/device-status')
@login_required
def device_status():
    """Device Status Page: ESP32 hardware connection status, pin configurations, LCD preview, sensor health."""
    return render_template('device_status.html')

# -------------------------------------------------------------
# REST APIs for Live Hardware Telemetry & ESP32 Integration
# -------------------------------------------------------------

@app.route('/api/telemetry/live')
@login_required
def api_live_telemetry():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Latest reading
    cursor.execute("SELECT * FROM telemetry ORDER BY id DESC LIMIT 1")
    latest = cursor.fetchone()

    # Simple temperature history (last 20 readings for simple chart)
    cursor.execute('''
        SELECT id, timestamp, rtc_timestamp, temperature, humidity, pressure, door_status, buzzer_active, data_source
        FROM telemetry
        ORDER BY id DESC
        LIMIT 20
    ''')
    history = list(reversed([dict(r) for r in cursor.fetchall()]))

    # Active/Unacknowledged Alerts count and list
    cursor.execute('''
        SELECT id, alert_type, severity, message, temperature_at_trigger, buzzer_triggered, rtc_timestamp, timestamp, acknowledged
        FROM alerts
        ORDER BY id DESC
        LIMIT 5
    ''')
    recent_alerts = [dict(a) for a in cursor.fetchall()]

    cursor.execute("SELECT COUNT(*) FROM alerts WHERE acknowledged = 0")
    active_alert_count = cursor.fetchone()[0]

    conn.close()

    configs = hardware_manager.get_config()
    latest_dict = dict(latest) if latest else None
    lcd_preview = hardware_manager.generate_lcd_preview(latest_dict)

    # Check ESP32 connectivity status
    # Considered live if heartbeat was received within the last 20 seconds
    last_hb = configs.get('last_esp32_heartbeat', '')
    is_esp32_online = False
    if last_hb:
        try:
            hb_time = datetime.strptime(last_hb, '%Y-%m-%d %H:%M:%S')
            is_esp32_online = (datetime.now() - hb_time).total_seconds() < 20
        except Exception:
            is_esp32_online = False

    return jsonify({
        "success": True,
        "latest": latest_dict,
        "lcd": lcd_preview,
        "history": history,
        "recent_alerts": recent_alerts,
        "active_alert_count": active_alert_count,
        "hardware_status": {
            "esp32_connected": is_esp32_online,
            "bmp280_enabled": (configs.get('bmp280_enabled', '1') == '1'),
            "battery_enabled": False, # Hardware circuit disabled
            "data_mode": "LIVE ESP32 HARDWARE" if is_esp32_online else "SIMULATED SENSORS (FALLBACK)"
        }
    })

@app.route('/api/telemetry/simulate-step', methods=['POST'])
@login_required
def api_simulate_step():
    """Generates the next simulated reading (used when ESP32 is not connected)."""
    data = request.get_json() or {}
    door_override = data.get('door_open') # None, True, or False
    temp_scenario = data.get('temp_scenario', 'normal') # 'normal', 'high', 'low'

    packet = hardware_manager.generate_simulated_packet(
        door_override=door_override,
        temp_scenario=temp_scenario
    )
    return jsonify({"success": True, "packet": packet})

@app.route('/api/hardware/toggle-bmp280', methods=['POST'])
@login_required
def api_toggle_bmp280():
    """Enable or disable the optional BMP280 pressure sensor."""
    data = request.get_json() or {}
    new_state = '1' if data.get('enabled') else '0'
    hardware_manager.set_config('bmp280_enabled', new_state)
    return jsonify({"success": True, "bmp280_enabled": new_state == '1'})

@app.route('/api/alerts/acknowledge/<int:alert_id>', methods=['POST'])
@login_required
def api_acknowledge_alert(alert_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE alerts SET acknowledged = 1 WHERE id = ?", (alert_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "alert_id": alert_id})

@app.route('/api/alerts/clear-all', methods=['POST'])
@login_required
def api_clear_alerts():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE alerts SET acknowledged = 1")
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "All alerts acknowledged."})

# -------------------------------------------------------------
# REST endpoint for physical ESP32 Hardware Integration
# -------------------------------------------------------------
@app.route('/api/esp32/telemetry', methods=['POST'])
def api_esp32_telemetry():
    """
    Physical ESP32 payload ingestion endpoint.
    JSON Payload format from ESP32:
    {
      "temperature": 4.62,          // DS18B20 (°C)
      "humidity": 55.4,             // AHT20 (%)
      "pressure": 1012.8,           // BMP280 (hPa, optional/null)
      "door_status": "Closed",      // Door Sensor ('Closed' or 'Open')
      "rtc_timestamp": "2026-11-18 23:20:05" // DS3231 RTC
    }
    """
    data = request.get_json()
    if not data or 'temperature' not in data:
        return jsonify({"success": False, "error": "Invalid ESP32 payload schema. 'temperature' is required."}), 400

    configs = hardware_manager.get_config()
    bmp_enabled = (configs.get('bmp280_enabled', '1') == '1')
    battery_enabled = False # Always disabled per hardware requirement

    temp = float(data.get('temperature'))
    humidity = float(data.get('humidity', 50.0))
    raw_pressure = data.get('pressure')
    pressure = float(raw_pressure) if (raw_pressure is not None and bmp_enabled) else None
    door_status = str(data.get('door_status', 'Closed')).capitalize()
    rtc_timestamp = str(data.get('rtc_timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S')))

    if temp > 8.0:
        temp_status = "High Temperature"
    elif temp < 2.0:
        temp_status = "Low Temperature"
    else:
        temp_status = "Safe"

    buzzer_active = 1 if (temp > 8.0 or temp < 2.0 or door_status == "Open") else 0

    packet = {
        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "rtc_timestamp": rtc_timestamp,
        "temperature": round(temp, 2),
        "humidity": round(humidity, 1),
        "pressure": round(pressure, 1) if pressure is not None else None,
        "pressure_enabled": 1 if bmp_enabled else 0,
        "door_status": door_status,
        "buzzer_active": buzzer_active,
        "temp_status": temp_status,
        "battery_voltage": None,
        "battery_enabled": 0,
        "data_source": "ESP32_HARDWARE"
    }

    hardware_manager.save_packet(packet)
    hardware_manager.evaluate_alerts(packet)
    hardware_manager.set_config('last_esp32_heartbeat', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    # Return LCD display lines back to ESP32 for direct 16x2 LCD rendering
    lcd_display = hardware_manager.generate_lcd_preview(packet)

    return jsonify({
        "success": True,
        "message": "Telemetry received from ESP32.",
        "buzzer_command": buzzer_active,
        "lcd_line1": lcd_display['line1'],
        "lcd_line2": lcd_display['line2']
    }), 200

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)
