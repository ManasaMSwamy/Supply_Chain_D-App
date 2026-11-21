/**
 * SupplyChain D-App Arduino UNO + DHT11 Telemetry Node
 * ==============================================
 * Hardware: Arduino UNO + DHT11 Temperature & Humidity Sensor
 *           + Optional GPS module (e.g., NEO-6M or any NMEA-output GPS)
 * Communication: USB Serial (JSON output)
 *
 * Required Arduino Libraries:
 *   - DHT sensor library (Adafruit Unified Sensor)
 *   - SoftwareSerial (built-in)
 *
 * Wiring (DHT11):
 *   DHT11 VCC  to 5V
 *   DHT11 DATA to Digital Pin 2
 *   DHT11 GND  to GND
 *
 * Wiring (GPS — ONLY if a GPS module is physically connected):
 *   GPS VCC  to 5V (or 3.3V depending on module)
 *   GPS GND  to GND
 *   GPS TX   to Digital Pin 3  (Arduino RX)
 *   GPS RX   to Digital Pin 4  (Arduino TX)
 *
 * Configuration:
 *   - Set DEVICE_ID below to a unique identifier
 *   - Set DHT_PIN if using a different digital pin
 *   - GPS is DISABLED by default. Set GPS_ENABLED to 1 and connect a GPS
 *     module to enable GPS coordinate reporting.
 */

#include <DHT.h>
#include <SoftwareSerial.h>

// --- HARDWARE CONFIGURATION ---
#define DHT_PIN          2          // Digital pin connected to DHT11 data pin
#define DHTTYPE          DHT11      // Sensor model
#define DEVICE_ID        "DHT11-001" // Unique sensor node identifier
#define SERIAL_BAUD      9600       // USB serial baud rate
#define READ_INTERVAL_MS 5000       // 5 seconds between readings

// --- GPS CONFIGURATION (OPTIONAL) ---
// Set GPS_ENABLED to 1 only if a GPS receiver/module is physically connected.
// Leave GPS_ENABLED as 0 for DHT11-only operation.
#define GPS_ENABLED      0
#define GPS_RX_PIN       3          // Arduino pin connected to GPS TX
#define GPS_TX_PIN       4          // Arduino pin connected to GPS RX
#define GPS_BAUD_RATE    9600       // Standard baud for most GPS modules

DHT dht(DHT_PIN, DHTTYPE);

#if GPS_ENABLED == 1
SoftwareSerial gpsSerial(GPS_RX_PIN, GPS_TX_PIN);

// GPS state
#define GPS_BUF_SIZE    128
char gpsBuf[GPS_BUF_SIZE];
uint8_t gpsBufIdx = 0;
float gpsLatitude = 0.0;
float gpsLongitude = 0.0;
bool gpsHasFix = false;
#endif

unsigned long lastReadTime = 0;

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(1000);

  Serial.println(F("========================================"));
  Serial.println(F("  SupplyChain D-App DHT11 Telemetry Node"));
  Serial.println(F("========================================"));
  Serial.print(F("  Device ID : "));
  Serial.println(F(DEVICE_ID));
  Serial.print(F("  Sensor    : DHT11"));
  Serial.print(F("  Pin       : D"));
  Serial.println(DHT_PIN);
  Serial.print(F("  Baud      : "));
  Serial.println(SERIAL_BAUD);
  Serial.print(F("  Interval  : "));
  Serial.print(READ_INTERVAL_MS / 1000);
  Serial.println(F(" seconds"));

#if GPS_ENABLED == 1
  Serial.println(F("  GPS       : ENABLED"));
  Serial.print(F("  GPS Pins  : RX=D"));
  Serial.print(GPS_RX_PIN);
  Serial.print(F(" TX=D"));
  Serial.println(GPS_TX_PIN);
#else
  Serial.println(F("  GPS       : DISABLED"));
#endif

  Serial.println(F("========================================"));
  Serial.println(F("  Status: Initializing sensor..."));
  Serial.println(F("========================================"));

  dht.begin();

#if GPS_ENABLED == 1
  gpsSerial.begin(GPS_BAUD_RATE);
  Serial.println(F("GPS 000000000000000 initialized."));
#endif
}

#if GPS_ENABLED == 1
void parseNmeaSentence(const char* sentence) {
  if (strncmp(sentence, "$GPGGA", 6) != 0) {
    return;
  }

  char buf[GPS_BUF_SIZE];
  strncpy(buf, sentence, GPS_BUF_SIZE - 1);
  buf[GPS_BUF_SIZE - 1] = '\0';

  char* tokens[15];
  uint8_t tokenCount = 0;
  char* p = strtok(buf, ",");
  while (p != NULL && tokenCount < 15) {
    tokens[tokenCount++] = p;
    p = strtok(NULL, ",");
  }

  if (tokenCount < 10) {
    return;
  }

  int fixQuality = atoi(tokens[6]);
  if (fixQuality == 0) {
    gpsHasFix = false;
    return;
  }

  float lat = atof(tokens[2]);
  if (lat != 0.0 && tokens[3] != NULL) {
    float latDeg = floor(lat / 100.0);
    float latMin = lat - (latDeg * 100.0);
    gpsLatitude = latDeg + (latMin / 60.0);
    if (tokens[3][0] == 'S') {
      gpsLatitude = -gpsLatitude;
    }
  }

  float lon = atof(tokens[4]);
  if (lon != 0.0 && tokens[5] != NULL) {
    float lonDeg = floor(lon / 100.0);
    float lonMin = lon - (lonDeg * 100.0);
    gpsLongitude = lonDeg + (lonMin / 60.0);
    if (tokens[5][0] == 'W') {
      gpsLongitude = -gpsLongitude;
    }
  }

  if (gpsLatitude >= -90.0 && gpsLatitude <= 90.0 &&
      gpsLongitude >= -180.0 && gpsLongitude <= 180.0) {
    gpsHasFix = true;
  } else {
    gpsHasFix = false;
  }
}

void processGpsData() {
  while (gpsSerial.available()) {
    char c = gpsSerial.read();
    if (c == '\n') {
      gpsBuf[gpsBufIdx] = '\0';
      if (gpsBufIdx > 0 && gpsBuf[gpsBufIdx - 1] == '\r') {
        gpsBuf[gpsBufIdx - 1] = '\0';
      }
      if (gpsBufIdx > 0) {
        parseNmeaSentence(gpsBuf);
      }
      gpsBufIdx = 0;
    } else if (c == '\r') {
      // Ignore
    } else {
      if (gpsBufIdx < GPS_BUF_SIZE - 1) {
        gpsBuf[gpsBufIdx++] = c;
      } else {
        gpsBufIdx = 0;
      }
    }
  }
}
#endif

void loop() {
#if GPS_ENABLED == 1
  processGpsData();
#endif

  unsigned long currentTime = millis();

  if (currentTime - lastReadTime >= READ_INTERVAL_MS) {
    lastReadTime = currentTime;

    float humidity = dht.readHumidity();
    float temperature = dht.readTemperature(); // Celsius

    // Validate DHT11 readings
    if (isnan(humidity) || isnan(temperature)) {
      Serial.print(F("{\"device_id\":\""));
      Serial.print(F(DEVICE_ID));
      Serial.print(F("\",\"temperature\":null,\"humidity\":null,\"sensor_status\":\"ERROR\""));
#if GPS_ENABLED == 1
      Serial.print(F(",\"gps_latitude\":null,\"gps_longitude\":null,\"gps_status\":\"NO_FIX\""));
#endif
      Serial.println(F("}"));
      return;
    }

    // Output JSON telemetry reading
    Serial.print(F("{\"device_id\":\""));
    Serial.print(F(DEVICE_ID));
    Serial.print(F("\",\"temperature\":"));
    Serial.print(temperature, 1);
    Serial.print(F(",\"humidity\":"));
    Serial.print(humidity, 1);
    Serial.print(F(",\"sensor_status\":\"OK\""));

#if GPS_ENABLED == 1
    if (gpsHasFix) {
      Serial.print(F(",\"gps_latitude\":"));
      Serial.print(gpsLatitude, 6);
      Serial.print(F(",\"gps_longitude\":"));
      Serial.print(gpsLongitude, 6);
      Serial.print(F(",\"gps_status\":\"FIX\""));
    } else {
      Serial.print(F(",\"gps_latitude\":null,\"gps_longitude\":null,\"gps_status\":\"NO_FIX\""));
    }
#endif

    Serial.println(F("}"));
  }
}
