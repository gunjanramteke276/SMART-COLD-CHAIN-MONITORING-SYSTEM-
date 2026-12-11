// Copy this file to config.h and fill in your values.
// Never commit config.h. It holds the Wi-Fi password and the device key.

#define WIFI_SSID "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"

// Use the computer IP address, not 127.0.0.1. The ESP32 is a separate host.
// Example: "http://192.168.1.20:8000/api"
#define API_BASE_URL "http://192.168.1.20:8000/api"

// Make this key on the Devices page. It is shown one time.
#define DEVICE_KEY "cck_replace_me"

#define FIRMWARE_VERSION "1.0.0"

// Seconds between readings. 30 is good for a demo. Use 300 for a real fridge.
#define SEND_INTERVAL_SECONDS 30

// Battery divider: (R1 + R2) / R2. Use 2.0 for two equal resistors.
#define BATTERY_DIVIDER_RATIO 2.0
