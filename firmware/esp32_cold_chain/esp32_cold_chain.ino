/*
 * Smart Cold Chain Monitoring System - ESP32 Hardware Node
 *
 * Sensors & peripherals:
 *   - DS18B20 (GPIO 4): Storage temperature
 *   - AHT20 (I2C SDA=21, SCL=22): Ambient temperature and humidity
 *   - BME280 (I2C 0x76 / 0x77): Atmospheric pressure
 *   - Reed switch (GPIO 27, INPUT_PULLUP): Door open/closed
 *   - Battery divider (GPIO 34): BAT+ -> 100k -> GPIO 34 -> 100k -> GND
 *   - Active buzzer (GPIO 25): Beeps when the box is out of the safe range
 *   - 16x2 I2C LCD (0x27): Rotating local status screens
 *
 * Telemetry:
 *   - Connects to Wi-Fi and POSTs JSON readings to API_BASE_URL + "/device/readings"
 *   - Authenticates with X-Device-Key from config.h
 *   - Sends immediately on startup (when sensors are valid), then every SEND_INTERVAL_SECONDS
 *
 * Required Arduino IDE Libraries:
 *   - OneWire (Paul Stoffregen)
 *   - DallasTemperature (Miles Burton)
 *   - Adafruit Unified Sensor
 *   - Adafruit BME280 Library
 *   - Adafruit AHTX0
 *   - LiquidCrystal I2C (Frank de Brabander)
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME280.h>
#include <Adafruit_AHTX0.h>
#include <LiquidCrystal_I2C.h>
#include <esp_task_wdt.h>

#include "config.h"

// Fallback when config.h does not set the ratio (two equal resistors).
#ifndef BATTERY_DIVIDER_RATIO
#define BATTERY_DIVIDER_RATIO 2.0
#endif

// PIN CONFIGURATION

#define DS18B20_PIN 4
#define DOOR_PIN 27
#define BATTERY_ADC_PIN 34
#define BUZZER_PIN 25

#define SDA_PIN 21
#define SCL_PIN 22

// SENSOR OBJECTS

OneWire oneWire(DS18B20_PIN);
DallasTemperature ds18b20(&oneWire);

Adafruit_BME280 bme;
Adafruit_AHTX0 aht;

LiquidCrystal_I2C lcd(0x27, 16, 2);

// SENSOR VARIABLES

float storageTemp = NAN;
float ambientTemp = NAN;
float humidity = NAN;
float pressure = NAN;

bool dsConnected = false;
bool bmeConnected = false;
bool ahtConnected = false;

bool doorOpen = false;

float batteryVoltage = NAN;
float batteryPct = NAN;

// ALARM SETTINGS

// A vaccine box must stay between 2 C and 8 C.
const float STORAGE_MIN_C = 2.0;
const float STORAGE_MAX_C = 8.0;

// One short beep every 2 seconds while the alarm is on.
const unsigned long BEEP_ON_MS = 150;
const unsigned long BEEP_OFF_MS = 1850;

bool alarmActive = false;
bool buzzerOn = false;
unsigned long previousBeepTime = 0;

// TIMING & DISPLAY VARIABLES

int screenNumber = 0;

unsigned long previousScreenTime = 0;
unsigned long previousSensorTime = 0;
unsigned long previousTelemetryTime = 0;
bool initialTelemetrySent = false;

const unsigned long SCREEN_INTERVAL = 3000;
const unsigned long SENSOR_INTERVAL = 1000;
const unsigned long TELEMETRY_INTERVAL = (unsigned long)SEND_INTERVAL_SECONDS * 1000UL;
const int MAX_ATTEMPTS = 3;

// READ ALL SENSORS

void readSensors() {
  // DS18B20: Storage temperature
  ds18b20.requestTemperatures();
  float temp = ds18b20.getTempCByIndex(0);

  dsConnected =
      temp != DEVICE_DISCONNECTED_C &&
      temp >= -55.0 &&
      temp <= 125.0;

  storageTemp = dsConnected ? temp : NAN;

  // AHT20: Ambient temperature and humidity
  if (ahtConnected) {
    sensors_event_t humidityEvent;
    sensors_event_t temperatureEvent;

    aht.getEvent(&humidityEvent, &temperatureEvent);

    float h = humidityEvent.relative_humidity;
    float t = temperatureEvent.temperature;

    humidity = (isfinite(h) && h >= 0.0 && h <= 100.0) ? h : NAN;
    ambientTemp = isfinite(t) ? t : NAN;
  } else {
    humidity = NAN;
    ambientTemp = NAN;
  }

  // BME280: Atmospheric pressure
  if (bmeConnected) {
    float p = bme.readPressure() / 100.0F;
    pressure = isfinite(p) ? p : NAN;
  } else {
    pressure = NAN;
  }

  // Door sensor (CLOSED pulls GPIO 27 to GND)
  doorOpen = digitalRead(DOOR_PIN) == HIGH;

  checkAlarm();
}

// BUZZER ALARM

// The alarm is on when the door is open or the storage temperature is out of
// the 2 C to 8 C range. A missing DS18B20 does not count as an alarm.
void checkAlarm() {
  bool tempOutOfRange =
      dsConnected &&
      isfinite(storageTemp) &&
      (storageTemp < STORAGE_MIN_C || storageTemp > STORAGE_MAX_C);

  alarmActive = doorOpen || tempOutOfRange;
}

// Short beep, then a pause. This does not use delay(), so the readings and the
// uploads keep their timing.
void updateBuzzer() {
  unsigned long now = millis();

  if (!alarmActive) {
    if (buzzerOn) {
      digitalWrite(BUZZER_PIN, LOW);
      buzzerOn = false;
    }
    previousBeepTime = now;
    return;
  }

  if (buzzerOn) {
    if (now - previousBeepTime >= BEEP_ON_MS) {
      digitalWrite(BUZZER_PIN, LOW);
      buzzerOn = false;
      previousBeepTime = now;
    }
  } else {
    if (now - previousBeepTime >= BEEP_OFF_MS) {
      digitalWrite(BUZZER_PIN, HIGH);
      buzzerOn = true;
      previousBeepTime = now;
    }
  }
}

// BATTERY LEVEL

// GPIO 34 sits behind the divider: BAT+ -> 100k -> GPIO 34 -> 100k -> GND.
float readBatteryVoltage() {
  uint32_t totalMv = 0;
  for (int i = 0; i < 16; i++) {
    totalMv += analogReadMilliVolts(BATTERY_ADC_PIN);
  }
  float pinVoltage = (totalMv / 16.0) / 1000.0;

  // An open pin floats near 0 V or picks up noise (about 0.3 V).
  float batteryVoltage = pinVoltage * BATTERY_DIVIDER_RATIO;

  // A single Li-ion cell stays between 2.0 V and 4.6 V. Anything else means
  // a loose wire, no divider, or the divider is on the boost converter output.
  // Report no value instead of a false number.
  if (batteryVoltage < 2.00 || batteryVoltage > 4.60) {
    return NAN;
  }
  return batteryVoltage;
}

// Rough Li-ion curve: 3.30 V = 0 %, 4.20 V = 100 %.
float batteryPercentFromVoltage(float voltage) {
  if (!isfinite(voltage)) {
    return NAN;
  }
  float pct = (voltage - 3.30) / (4.20 - 3.30) * 100.0;
  return constrain(pct, 0.0, 100.0);
}

// WI-FI & BACKEND TELEMETRY

// Wi-Fi runs without wait loops. No function stops the loop to join the
// network, because a blocked loop stops the buzzer and the LCD. The board
// starts a join, and loop() checks the result and starts a new join when the
// link stays down.
const unsigned long WIFI_RETRY_MIN_MS = 5000UL;
const unsigned long WIFI_RETRY_MAX_MS = 60000UL;
const unsigned long WIFI_RESTART_AFTER_MS = 5UL * 60UL * 1000UL;

bool wifiStarted = false;
bool wifiConnected = false;
bool sendNow = false;
unsigned long wifiLastAttemptMs = 0;
unsigned long wifiBackoffMs = WIFI_RETRY_MIN_MS;
unsigned long wifiDownSinceMs = 0;

void startWifi() {
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  // No modem sleep: a sleeping radio drops uploads and answers ping slowly.
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);

  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  wifiStarted = true;
  wifiLastAttemptMs = millis();
  wifiDownSinceMs = wifiLastAttemptMs;
  Serial.printf("Wi-Fi: joining \"%s\" (no wait)\n", WIFI_SSID);
}

void beginWifiAttempt() {
  Serial.printf("Wi-Fi: new join, next try in %lu s\n", wifiBackoffMs / 1000UL);
  WiFi.disconnect(false, false);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  wifiLastAttemptMs = millis();
  wifiBackoffMs = min(wifiBackoffMs * 2UL, WIFI_RETRY_MAX_MS);
}

// Call this from loop(). It never waits.
void updateWifi() {
  if (!wifiStarted) {
    return;
  }

  unsigned long now = millis();

  if (WiFi.status() == WL_CONNECTED) {
    if (!wifiConnected) {
      wifiConnected = true;
      wifiBackoffMs = WIFI_RETRY_MIN_MS;
      Serial.print("Wi-Fi: connected, IP ");
      Serial.print(WiFi.localIP());
      Serial.printf(" | RSSI %d dBm\n", WiFi.RSSI());
      // After a rejoin, send the first reading at once.
      sendNow = true;
    }
    return;
  }

  if (wifiConnected) {
    wifiConnected = false;
    wifiDownSinceMs = now;
    Serial.println("Wi-Fi: link lost, retrying in the background");
  }

  if (now - wifiLastAttemptMs >= wifiBackoffMs) {
    beginWifiAttempt();
  }

  // A long outage that no retry fixes needs a clean start.
  if (now - wifiDownSinceMs >= WIFI_RESTART_AFTER_MS) {
    Serial.println("Wi-Fi: down too long, restarting the board");
    Serial.flush();
    ESP.restart();
  }
}

bool sendReading(float temperatureC, float humidityPct, bool isDoorOpen,
                 float batteryLevel) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Telemetry skipped: Wi-Fi not connected.");
    return false;
  }

  char payload[256];
  char batteryField[8];

  if (isfinite(batteryLevel)) {
    snprintf(batteryField, sizeof(batteryField), "%.1f", batteryLevel);
  } else {
    strcpy(batteryField, "null");
  }

  snprintf(
      payload,
      sizeof(payload),
      "{\"temperature_c\":%.2f,\"humidity_pct\":%.2f,\"door_open\":%s,"
      "\"power_on\":true,\"battery_pct\":%s,\"firmware_version\":\"%s\"}",
      temperatureC,
      humidityPct,
      isDoorOpen ? "true" : "false",
      batteryField,
      FIRMWARE_VERSION);

  String url = String(API_BASE_URL) + "/device/readings";

  for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
    // A slow server must not trip the watchdog.
    esp_task_wdt_reset();

    HTTPClient http;
    http.begin(url);
    http.setTimeout(10000);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-Device-Key", DEVICE_KEY);

    Serial.printf("POST %s (attempt %d/%d)...\n", url.c_str(), attempt, MAX_ATTEMPTS);
    int code = http.POST((uint8_t *)payload, strlen(payload));
    String response = http.getString();
    http.end();

    if (code == 201) {
      Serial.printf("Backend response [%d]: %s\n", code, response.c_str());
      Serial.println("Telemetry status: SENT OK");
      return true;
    }

    Serial.printf("Backend error [%d]: %s\n", code, response.c_str());
    if (attempt < MAX_ATTEMPTS) {
      delay(2000);
    }
  }

  Serial.println("Telemetry status: SEND FAILED");
  return false;
}

void trySendTelemetry() {
  Serial.println("\n===== TELEMETRY TRANSMISSION =====");
  if (!dsConnected || storageTemp < -90.0 || storageTemp > 60.0) {
    Serial.println("Telemetry skipped: DS18B20 storage temperature invalid.");
    return;
  }
  if (!isfinite(humidity) || humidity < 0.0 || humidity > 100.0) {
    Serial.println("Telemetry skipped: AHT20 humidity invalid.");
    return;
  }

  batteryVoltage = readBatteryVoltage();
  batteryPct = batteryPercentFromVoltage(batteryVoltage);

  if (isfinite(batteryVoltage)) {
    Serial.printf("Battery: %.2f V (%.0f %%)\n", batteryVoltage, batteryPct);
  } else {
    Serial.println("Battery: no valid reading (loose or unpowered divider), battery_pct stays null");
  }

  sendReading(storageTemp, humidity, doorOpen, batteryPct);
}

// SCREEN 1: STORAGE TEMPERATURE

void screen1() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Storage Temp:");
  lcd.setCursor(0, 1);

  if (dsConnected) {
    lcd.print(storageTemp, 2);
    lcd.print((char)223);
    lcd.print("C");
  } else {
    lcd.print("Sensor Error");
  }
}

// SCREEN 2: HUMIDITY

void screen2() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Humidity:");
  lcd.setCursor(0, 1);

  if (isfinite(humidity)) {
    lcd.print(humidity, 1);
    lcd.print(" %");
  } else {
    lcd.print("Sensor Error");
  }
}

// SCREEN 3: AMBIENT TEMPERATURE

void screen3() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Ambient Temp:");
  lcd.setCursor(0, 1);

  if (isfinite(ambientTemp)) {
    lcd.print(ambientTemp, 1);
    lcd.print((char)223);
    lcd.print("C");
  } else {
    lcd.print("Sensor Error");
  }
}

// SCREEN 4: DOOR STATUS

void screen4() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Door Status:");
  lcd.setCursor(0, 1);
  lcd.print(doorOpen ? "OPEN" : "CLOSED");
}

// AUTOMATIC SCREEN ROTATION

void rotateDisplay() {
  if (millis() - previousScreenTime >= SCREEN_INTERVAL) {
    previousScreenTime = millis();
    screenNumber = (screenNumber + 1) % 4;

    switch (screenNumber) {
      case 0:
        screen1();
        break;
      case 1:
        screen2();
        break;
      case 2:
        screen3();
        break;
      case 3:
        screen4();
        break;
    }
  }
}

// WATCHDOG

// If the loop stops for longer than this, the task watchdog restarts the
// board, so a hang fixes itself without a person at the table.
const unsigned long WATCHDOG_TIMEOUT_S = 45;

void startWatchdog() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  esp_task_wdt_config_t watchdogConfig;
  watchdogConfig.timeout_ms = WATCHDOG_TIMEOUT_S * 1000UL;
  watchdogConfig.idle_core_mask = 0;
  watchdogConfig.trigger_panic = true;

  if (esp_task_wdt_reconfigure(&watchdogConfig) != ESP_OK) {
    esp_task_wdt_init(&watchdogConfig);
  }
#else
  esp_task_wdt_init(WATCHDOG_TIMEOUT_S, true);
#endif

  // Watch the Arduino loop task. An error only means it is already watched.
  esp_task_wdt_add(NULL);
  Serial.printf("Watchdog: on, %lu s\n", WATCHDOG_TIMEOUT_S);
}

// SETUP

void setup() {
  Serial.begin(115200);
  delay(300);

  Serial.println("\n=== SMART COLD CHAIN ESP32 STARTUP ===");
  Serial.printf("Firmware Version: %s\n", FIRMWARE_VERSION);
  Serial.printf("API Base URL: %s\n", API_BASE_URL);
  Serial.printf("Send Interval: %lu s\n", (unsigned long)SEND_INTERVAL_SECONDS);

  Wire.begin(SDA_PIN, SCL_PIN);

  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("SMART COLD CHAIN");
  lcd.setCursor(0, 1);
  lcd.print("Initializing...");

  // DS18B20
  ds18b20.begin();

  // BME280: Try both common addresses
  bmeConnected = bme.begin(0x76);
  if (!bmeConnected) {
    bmeConnected = bme.begin(0x77);
  }

  // AHT20
  ahtConnected = aht.begin();

  // Door sensor
  pinMode(DOOR_PIN, INPUT_PULLUP);

  // Buzzer: low at start, then one short self-test beep
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(BUZZER_PIN, HIGH);
  delay(150);
  digitalWrite(BUZZER_PIN, LOW);

  // Battery divider input: 12-bit ADC, 11 dB range (about 0-3.1 V at the pin)
  analogReadResolution(12);
  analogSetPinAttenuation(BATTERY_ADC_PIN, ADC_11db);

  // Perform initial read before reporting sensor status
  readSensors();

  Serial.println("Sensor Initialization:");
  Serial.print("DS18B20: ");
  Serial.println(dsConnected ? "Connected" : "Check sensor");
  Serial.print("BME280: ");
  Serial.println(bmeConnected ? "Connected" : "Not detected");
  Serial.print("AHT20: ");
  Serial.println(ahtConnected ? "Connected" : "Not detected");

  startWatchdog();
  startWifi();

  screen1();

  previousScreenTime = millis();
  previousSensorTime = millis();
  previousTelemetryTime = millis();

  Serial.println("System Ready!");
}

// MAIN LOOP

void loop() {
  // Sensor updates every 1 second
  if (millis() - previousSensorTime >= SENSOR_INTERVAL) {
    previousSensorTime = millis();
    readSensors();

    Serial.println("\n----- SENSOR DATA -----");
    Serial.print("Storage Temperature: ");
    Serial.println(storageTemp);
    Serial.print("Ambient Temperature: ");
    Serial.println(ambientTemp);
    Serial.print("Humidity: ");
    Serial.println(humidity);
    Serial.print("Pressure: ");
    Serial.println(pressure);
    Serial.print("Door: ");
    Serial.println(doorOpen ? "OPEN" : "CLOSED");
    Serial.print("Alarm: ");
    Serial.println(alarmActive ? "ON" : "OFF");

    if (!initialTelemetrySent) {
      initialTelemetrySent = true;
      previousTelemetryTime = millis();
      trySendTelemetry();
    }
  }

  // Periodic backend telemetry
  if (millis() - previousTelemetryTime >= TELEMETRY_INTERVAL) {
    previousTelemetryTime = millis();
    trySendTelemetry();
  }

  // Rotate LCD every 3 seconds
  rotateDisplay();

  // Beep while the alarm is on
  updateBuzzer();

  // Wi-Fi check and rejoin, without waiting
  updateWifi();

  // Send at once after a rejoin
  if (sendNow && WiFi.status() == WL_CONNECTED) {
    sendNow = false;
    previousTelemetryTime = millis();
    trySendTelemetry();
  }

  // Show the watchdog that the loop is still alive
  esp_task_wdt_reset();
}
