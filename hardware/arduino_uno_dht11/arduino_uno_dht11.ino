/*
 * Arduino UNO + DHT11 Real Hardware Firmware
 * ============================================
 * Target: Arduino UNO + DHT11 temperature/humidity sensor
 * Connectivity: USB Serial (9600 baud) -> Python bridge -> PharmaTrack backend
 * 
 * Required Arduino libraries (install via Library Manager):
 *   - DHT sensor library (Adafruit Unified Sensor)
 *   - ArduinoJson (v6+)
 * 
 * Wiring (default):
 *   DHT11 VCC  to 5V
 *   DHT11 DATA to D2
 *   DHT11 GND  to GND
 * 
 * Configuration:
 *   Edit the CONFIGURATION section below before flashing.
 */

#include <ArduinoJson.h>
#include <DHT.h>

// ===========================================================================
// CONFIGURATION — EDIT THESE VALUES BEFORE FLASHING
// ===========================================================================
#define DEVICE_ID             "DHT11-001"
#define DHT_PIN               3
#define DHT_TYPE              DHT11
#define SERIAL_BAUD_RATE      9600
#define TELEMETRY_INTERVAL_MS 2000
// ===========================================================================

// Initialize DHT sensor
DHT dht(DHT_PIN, DHT_TYPE);

unsigned long last_telemetry_ms = 0;

void setup() {
  Serial.begin(SERIAL_BAUD_RATE);
  delay(1000);

  Serial.println();
  Serial.println("============================================");
  Serial.println("  Arduino UNO + DHT11 SupplyChain D-App IoT Firmware");
  Serial.println("============================================");
  Serial.print("  Device ID : ");
  Serial.println(DEVICE_ID);
  Serial.print("  DHT Pin   : ");
  Serial.println(DHT_PIN);
  Serial.print("  Baud Rate : ");
  Serial.println(SERIAL_BAUD_RATE);
  Serial.print("  Interval  : ");
  Serial.print(TELEMETRY_INTERVAL_MS);
  Serial.println(" ms");
  Serial.println("============================================");

  dht.begin();
}

void loop() {
  unsigned long now = millis();
  if (now - last_telemetry_ms >= TELEMETRY_INTERVAL_MS) {
    last_telemetry_ms = now;

    float temperature = dht.readTemperature();
    float humidity = dht.readHumidity();
    String sensor_status = "OK";

    if (isnan(temperature) || isnan(humidity)) {
      Serial.println("ERROR: Failed to read from DHT11 sensor.");
      sensor_status = "ERROR";
      temperature = 0.0;
      humidity = 0.0;
    } else {
      // DHT11 physical limits (datasheet)
      if (temperature < 0.0 || temperature > 50.0) {
        Serial.print("WARNING: Temperature ");
        Serial.print(temperature, 2);
        Serial.println("°C out of DHT11 range. Marking ERROR.");
        sensor_status = "ERROR";
      }
      if (humidity < 20.0 || humidity > 80.0) {
        Serial.print("WARNING: Humidity ");
        Serial.print(humidity, 2);
        Serial.println("% out of DHT11 range. Marking ERROR.");
        sensor_status = "ERROR";
      }
    }

    StaticJsonDocument<256> doc;
    doc["device_id"] = DEVICE_ID;
    doc["temperature"] = temperature;
    doc["humidity"] = humidity;
    doc["sensor_status"] = sensor_status;

    String output;
    serializeJson(doc, output);
    Serial.println(output);
  }

  delay(100);
}