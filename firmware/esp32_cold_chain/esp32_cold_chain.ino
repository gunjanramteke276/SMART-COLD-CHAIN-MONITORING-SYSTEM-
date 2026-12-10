/*
 * Smart Cold Chain Monitoring System - ESP32 node
 *
 * Reads one DS18B20 temperature probe, one DHT22 humidity sensor, one door
 * reed switch and the battery voltage. Sends one JSON reading to the API
 * every SEND_INTERVAL_MINUTES, then sleeps.
 *
 * Copy config.example.h to config.h and fill in your values first.
 *
 * Libraries (Arduino IDE > Library Manager):
 *   - OneWire by Paul Stoffregen
 *   - DallasTemperature by Miles Burton
 *   - DHT sensor library by Adafruit
 *   - Adafruit Unified Sensor
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <DHT.h>

#include "config.h"

#define ONE_WIRE_PIN 4
#define DHT_PIN 15
#define DOOR_PIN 27
#define BATTERY_PIN 34

OneWire oneWire(ONE_WIRE_PIN);
DallasTemperature tempSensor(&oneWire);
DHT dht(DHT_PIN, DHT22);

const int MAX_ATTEMPTS = 3;

float readBatteryPercent() {
  int raw = analogRead(BATTERY_PIN);
  float volts = (raw / 4095.0) * 3.3 * BATTERY_DIVIDER_RATIO;
  float pct = ((volts - 3.30) / (4.20 - 3.30)) * 100.0;
  if (pct < 0.0) pct = 0.0;
  if (pct > 100.0) pct = 100.0;
  return pct;
}

bool connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
    delay(500);
  }
  return WiFi.status() == WL_CONNECTED;
}

bool sendReading(float temperatureC, float humidityPct, bool doorOpen, float batteryPct) {
  char payload[320];
  snprintf(
      payload,
      sizeof(payload),
      "{\"temperature_c\":%.2f,\"humidity_pct\":%.2f,\"door_open\":%s,"
      "\"power_on\":true,\"battery_pct\":%.1f,\"firmware_version\":\"%s\"}",
      temperatureC,
      humidityPct,
      doorOpen ? "true" : "false",
      batteryPct,
      FIRMWARE_VERSION);

  String url = String(API_BASE_URL) + "/device/readings";

  for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
    HTTPClient http;
    http.begin(url);
    http.setTimeout(10000);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-Device-Key", DEVICE_KEY);

    int code = http.POST((uint8_t *)payload, strlen(payload));
    http.end();

    if (code == 201) {
      return true;
    }
    Serial.printf("Send failed with code %d (attempt %d)\n", code, attempt);
    delay(5000);
  }
  return false;
}

void setup() {
  Serial.begin(115200);
  delay(200);

  pinMode(DOOR_PIN, INPUT_PULLUP);
  analogReadResolution(12);

  tempSensor.begin();
  tempSensor.setResolution(12);
  dht.begin();

  tempSensor.requestTemperatures();
  float temperatureC = tempSensor.getTempCByIndex(0);
  if (temperatureC < -90.0 || temperatureC > 60.0) {
    Serial.println("DS18B20 read failed. No reading sent.");
    goToSleep();
  }

  float humidityPct = dht.readHumidity();
  if (isnan(humidityPct)) {
    Serial.println("DHT22 read failed. No reading sent.");
    goToSleep();
  }

  // The reed switch pulls the pin to GND when the door is closed.
  bool doorOpen = digitalRead(DOOR_PIN) == HIGH;
  float batteryPct = readBatteryPercent();

  if (!connectWifi()) {
    Serial.println("Wi-Fi failed. No reading sent.");
    goToSleep();
  }

  bool sent = sendReading(temperatureC, humidityPct, doorOpen, batteryPct);
  Serial.printf(
      "Temp %.2f C, humidity %.2f %%, door %s, battery %.1f %%, sent: %s\n",
      temperatureC,
      humidityPct,
      doorOpen ? "open" : "closed",
      batteryPct,
      sent ? "yes" : "no");

  goToSleep();
}

void goToSleep() {
  WiFi.disconnect(true);
  esp_sleep_enable_timer_wakeup((uint64_t)SEND_INTERVAL_MINUTES * 60ULL * 1000000ULL);
  esp_deep_sleep_start();
}

void loop() {
  // The board sleeps at the end of setup(). This never runs.
}
