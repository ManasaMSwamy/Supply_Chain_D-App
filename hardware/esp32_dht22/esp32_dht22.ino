/*
 * ESP32 + DHT22 + NEO-6M Real Hardware Firmware
 * =============================================
 * Target: ESP32 development board + DHT22 temperature/humidity sensor + NEO-6M GPS module
 * Connectivity: Wi-Fi -> HTTPS POST to SupplyChain D-App backend
 * 
 * Required Arduino libraries (install via Library Manager):
 *   - DHT sensor library (Adafruit Unified Sensor)
 *   - Adafruit DHT22 (or DHT Unified)
 *   - ArduinoJson (v6+)
 *   - WiFi (built-in ESP32 core)
 *
 * Wiring (default):
 *   DHT22 VCC  to 3.3V
 *   DHT22 DATA to GPIO 4
 *   DHT22 GND  to GND
 *
 *   NEO-6M VCC  to 5V (or 3.3V depending on module)
 *   NEO-6M GND  to GND
 *   NEO-6M TX   to GPIO 16 (ESP32 RX2)
 *   NEO-6M RX   to GPIO 17 (ESP32 TX2)
 *
 * Configuration:
 *   Edit the CONFIGURATION section below before flashing.
 *   Do NOT hardcode real credentials in version control.
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <DHT.h>
#include <time.h>

// ===========================================================================
// CONFIGURATION — EDIT THESE VALUES BEFORE FLASHING
// ===========================================================================
#define WIFI_SSID       "MMS"
#define WIFI_PASSWORD   "12345678"
#define BACKEND_URL     "http://10.177.182.159:8000"
#define DEVICE_ID       "ESP32-001"
#define BATCH_ID        "7decc9a3-4f85-4cb2-af39-d3127943f8aa"
#define TELEMETRY_PATH  "/api/telemetry"
#define DHT_PIN         4
#define DHT_TYPE        DHT22
#define GPS_BAUD_RATE   9600
#define GPS_RX_PIN      16
#define GPS_TX_PIN      17
#define TELEMETRY_INTERVAL_SECONDS  30
#define MAX_HTTP_RETRIES            3
#define HTTP_TIMEOUT_MS             10000
// ===========================================================================

// Initialize DHT sensor
DHT dht(DHT_PIN, DHT_TYPE);

// Initialize GPS serial
HardwareSerial GPS_Serial(2);

// GPS NMEA buffer
#define GPS_BUF_SIZE 128
char gps_buf[GPS_BUF_SIZE];
uint8_t gps_buf_idx = 0;
bool gps_sentence_ready = false;

// Latest valid GPS coordinates (null until fix obtained)
float gps_latitude = 0.0;
float gps_longitude = 0.0;
bool gps_has_fix = false;

// Retry/backoff state
unsigned long last_telemetry_ms = 0;
int http_retry_count = 0;
const unsigned long RETRY_BACKOFF_MS = 2000;  // 2 seconds between retries

// ===========================================================================
// GPS NMEA PARSER
// ===========================================================================

void parse_nmea_sentence(const char* sentence) {
  // We only care about $GPGGA sentences
  if (strncmp(sentence, "$GPGGA", 6) != 0) {
    return;
  }

  // Tokenize by comma
  char buf[GPS_BUF_SIZE];
  strncpy(buf, sentence, GPS_BUF_SIZE - 1);
  buf[GPS_BUF_SIZE - 1] = '\0';

  char* tokens[15];
  uint8_t token_count = 0;
  char* p = strtok(buf, ",");
  while (p != NULL && token_count < 15) {
    tokens[token_count++] = p;
    p = strtok(NULL, ",");
  }

  // GPGGA fields:
  // 0: $GPGGA
  // 1: Time
  // 2: Latitude
  // 3: N/S
  // 4: Longitude
  // 5: E/W
  // 6: Fix quality (0=invalid, 1=GPS, 2=DGPS)
  // 7: Satellites
  // 8: HDOP
  // 9: Altitude
  // ...

  if (token_count < 10) {
    return;
  }

  // Check fix quality
  int fix_quality = atoi(tokens[6]);
  if (fix_quality == 0) {
    gps_has_fix = false;
    return;
  }

  // Parse latitude (DDMM.MMMM -> decimal degrees)
  float lat = atof(tokens[2]);
  if (lat != 0.0 && tokens[3] != NULL) {
    float lat_deg = floor(lat / 100.0);
    float lat_min = lat - (lat_deg * 100.0);
    gps_latitude = lat_deg + (lat_min / 60.0);
    if (tokens[3][0] == 'S') {
      gps_latitude = -gps_latitude;
    }
  }

  // Parse longitude (DDDMM.MMMM -> decimal degrees)
  float lon = atof(tokens[4]);
  if (lon != 0.0 && tokens[5] != NULL) {
    float lon_deg = floor(lon / 100.0);
    float lon_min = lon - (lon_deg * 100.0);
    gps_longitude = lon_deg + (lon_min / 60.0);
    if (tokens[5][0] == 'W') {
      gps_longitude = -gps_longitude;
    }
  }

  // Validate ranges
  if (gps_latitude >= -90.0 && gps_latitude <= 90.0 &&
      gps_longitude >= -180.0 && gps_longitude <= 180.0) {
    gps_has_fix = true;
  } else {
    gps_has_fix = false;
  }
}

void process_gps_data() {
  while (GPS_Serial.available()) {
    char c = GPS_Serial.read();

    if (c == '\n') {
      gps_buf[gps_buf_idx] = '\0';
      if (gps_buf_idx > 0 && gps_buf[gps_buf_idx - 1] == '\r') {
        gps_buf[gps_buf_idx - 1] = '\0';
      }
      if (gps_buf_idx > 0) {
        parse_nmea_sentence(gps_buf);
      }
      gps_buf_idx = 0;
      gps_sentence_ready = true;
    } else if (c == '\r') {
      // Ignore carriage return, handled above
    } else {
      if (gps_buf_idx < GPS_BUF_SIZE - 1) {
        gps_buf[gps_buf_idx++] = c;
      } else {
        // Buffer overflow, reset
        gps_buf_idx = 0;
      }
    }
  }
}

void connectWiFi() {
  Serial.printf("Connecting to Wi-Fi SSID: %s ...\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 40) {
    delay(500);
    Serial.print(".");
    attempts++;
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("Wi-Fi connected. IP: %s | RSSI: %d dBm\n",
                  WiFi.localIP().toString().c_str(),
                  WiFi.RSSI());
  } else {
    Serial.println("ERROR: Wi-Fi connection failed. Will retry on next loop.");
  }
}

String buildTelemetryPayload(float temperature, float humidity, const String& sensor_status) {
  StaticJsonDocument<512> doc;

  doc["device_id"]   = DEVICE_ID;
  doc["batch_id"]    = BATCH_ID;
  doc["temperature"] = temperature;
  doc["humidity"]    = humidity;
  doc["sensor_status"] = sensor_status;

  // GPS: send actual coordinates if fix is valid, otherwise send null
  if (gps_has_fix) {
    doc["gps_latitude"] = gps_latitude;
    doc["gps_longitude"] = gps_longitude;
  } else {
    doc["gps_latitude"] = nullptr;
    doc["gps_longitude"] = nullptr;
  }

  // Optional timestamp from ESP32 (ISO-8601 UTC)
  time_t now = time(nullptr);

  if (now > 1000000000) {
      struct tm timeinfo;
      gmtime_r(&now, &timeinfo);

      char ts[32];
      strftime(ts, sizeof(ts), "%Y-%m-%dT%H:%M:%SZ", &timeinfo);

      doc["timestamp"] = ts;
  }

  String output;
  serializeJson(doc, output);
  return output;
}

bool postTelemetry(const String& payload) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Wi-Fi not connected. Skipping telemetry POST.");
    return false;
  }

  String url = String(BACKEND_URL) + String(TELEMETRY_PATH);
  Serial.printf("POST %s\n", url.c_str());
  Serial.printf("Payload: %s\n", payload.c_str());

  HTTPClient http;
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.setTimeout(HTTP_TIMEOUT_MS);

  int http_code = http.POST(payload);
  String response = http.getString();
  http.end();

  Serial.printf("HTTP %d | Response: %s\n", http_code, response.c_str());

  bool success = (http_code >= 200 && http_code < 300);
  if (!success) {
    Serial.printf("ERROR: HTTP POST failed with code %d\n", http_code);
  }
  return success;
}

void readAndSendTelemetry() {
  // Process any incoming GPS data
  process_gps_data();

  float temperature = dht.readTemperature();
  float humidity    = dht.readHumidity();
  String sensor_status = "OK";

  // Validate DHT22 readings
  if (isnan(temperature) || isnan(humidity)) {
    Serial.println("ERROR: Failed to read from DHT22 sensor.");
    sensor_status = "ERROR";
    temperature = 0.0;
    humidity = 0.0;
  } else {
    // DHT22 physical limits (datasheet)
    if (temperature < -40.0 || temperature > 80.0) {
      Serial.printf("WARNING: Temperature %.2f°C out of DHT22 range. Marking ERROR.\n", temperature);
      sensor_status = "ERROR";
    }
    if (humidity < 0.0 || humidity > 100.0) {
      Serial.printf("WARNING: Humidity %.2f%% out of DHT22 range. Marking ERROR.\n", humidity);
      sensor_status = "ERROR";
    }
  }

  if (gps_has_fix) {
    Serial.printf("GPS Fix: lat=%.6f, lon=%.6f\n", gps_latitude, gps_longitude);
  } else {
    Serial.println("GPS: No fix — sending null coordinates");
  }

  Serial.printf("Reading: Temp=%.2f°C  Humidity=%.2f%%  Status=%s\n",
                temperature, humidity, sensor_status.c_str());

  String payload = buildTelemetryPayload(temperature, humidity, sensor_status);

  bool sent = false;
  for (int attempt = 1; attempt <= MAX_HTTP_RETRIES; attempt++) {
    Serial.printf("Attempt %d/%d ...\n", attempt, MAX_HTTP_RETRIES);
    if (postTelemetry(payload)) {
      sent = true;
      http_retry_count = 0;
      break;
    }
    http_retry_count++;
    if (attempt < MAX_HTTP_RETRIES) {
      Serial.printf("Retrying in %lu ms ...\n", RETRY_BACKOFF_MS);
      delay(RETRY_BACKOFF_MS);
    }
  }

  if (!sent) {
    Serial.printf("ERROR: Telemetry NOT delivered after %d attempts.\n", MAX_HTTP_RETRIES);
  }
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("============================================");
  Serial.println("  ESP32 + DHT22 + NEO-6M SupplyChain D-App IoT Firmware");
  Serial.println("============================================");
  Serial.printf("  Device ID : %s\n", DEVICE_ID);
  Serial.printf("  Batch ID  : %s\n", BATCH_ID);
  Serial.printf("  Backend   : %s%s\n", BACKEND_URL, TELEMETRY_PATH);
  Serial.printf("  Interval  : %d seconds\n", TELEMETRY_INTERVAL_SECONDS);
  Serial.printf("  DHT Pin   : %d\n", DHT_PIN);
  Serial.printf("  GPS Pins  : RX=%d TX=%d @ %d baud\n", GPS_RX_PIN, GPS_TX_PIN, GPS_BAUD_RATE);
  Serial.println("============================================");

  dht.begin();

  // Initialize GPS serial (Serial2)
  GPS_Serial.begin(GPS_BAUD_RATE, SERIAL_8N1, GPS_RX_PIN, GPS_TX_PIN);
  Serial.printf("GPS serial started on pins %d (RX) / %d (TX)\n", GPS_RX_PIN, GPS_TX_PIN);

  connectWiFi();
}

void loop() {
  // Maintain Wi-Fi connection
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Wi-Fi disconnected. Attempting reconnect ...");
    connectWiFi();
  }

  unsigned long now = millis();
  if (now - last_telemetry_ms >= (TELEMETRY_INTERVAL_SECONDS * 1000UL)) {
    last_telemetry_ms = now;
    readAndSendTelemetry();
  }

  delay(1000);
}
