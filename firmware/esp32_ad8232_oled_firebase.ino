/*
 * Spektral Nabız | ESP32 + AD8232 + SSD1306 OLED
 * 250 Hz ADC sampling on a dedicated FreeRTOS task. Network/Firebase work runs
 * separately so a slow HTTPS request does not pause the sampling task.
 * Short network outages are buffered in a bounded RAM queue; oldest queued
 * packets are dropped only if that queue fills. This is an educational prototype,
 * not a medical device.
 */
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <time.h>

#if __has_include("secrets.h")
#include "secrets.h"
#else
#error "firmware/secrets.h.example dosyasini secrets.h olarak kopyalayip cihaz bilgilerini doldurun."
#endif

static const char *WIFI_SSID = SN_WIFI_SSID;
static const char *WIFI_PASSWORD = SN_WIFI_PASSWORD;
static const char *FIREBASE_API_KEY = SN_FIREBASE_API_KEY;
static const char *FIREBASE_DB_URL = SN_FIREBASE_DB_URL;
static const char *DEVICE_EMAIL = SN_DEVICE_EMAIL;
static const char *DEVICE_PASSWORD = SN_DEVICE_PASSWORD;
static const char *GROUP_ID = SN_GROUP_ID;

constexpr int ECG_PIN = 34;                 // ADC1: usable while Wi-Fi is active
constexpr int LO_PLUS_PIN = 26;
constexpr int LO_MINUS_PIN = 27;
constexpr bool USE_LEAD_OFF_PINS = false;   // set true only after wiring LO+ / LO-
constexpr int OLED_SDA = 21;
constexpr int OLED_SCL = 22;
constexpr uint8_t OLED_ADDRESS = 0x3C;
constexpr uint16_t SAMPLE_RATE_HZ = 250;
constexpr size_t PACKET_SAMPLES = 250;       // one second of ECG per packet
constexpr uint32_t SAMPLE_PERIOD_MS = 1000UL / SAMPLE_RATE_HZ;
constexpr UBaseType_t PACKET_QUEUE_LENGTH = 10;
constexpr uint32_t HISTORY_PACKETS = 180;

struct ECGPacket {
  uint16_t samples[PACKET_SAMPLES];
  bool leadOff;
};

Adafruit_SSD1306 display(128, 64, &Wire, -1);
QueueHandle_t packetQueue = nullptr;
NetworkClientSecure secureClient;
String idToken;
String refreshToken;
uint32_t tokenRefreshAt = 0;
uint32_t lastAuthAttemptMs = 0;
uint32_t sequenceNumber = 0;
uint32_t lastDisplayMs = 0;
uint32_t droppedPacketCount = 0;
uint16_t waveform[128] = {0};
size_t waveformIndex = 0;
String deviceStatus = "BOOT";
bool oledReady = false;
ECGPacket pendingPacket;
bool hasPendingPacket = false;

String trimSlashes(String value) {
  while (value.endsWith("/")) value.remove(value.length() - 1);
  return value;
}

bool validGroupId() {
  const String group = GROUP_ID;
  if (group.isEmpty() || group.length() > 48) return false;
  for (size_t i = 0; i < group.length(); i++) {
    const char c = group[i];
    if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
          (c >= '0' && c <= '9') || c == '_' || c == '-')) return false;
  }
  return true;
}

void drawStatus() {
  if (!oledReady) return;
  const uint32_t now = millis();
  if (now - lastDisplayMs < 150) return;
  lastDisplayMs = now;
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);
  display.setCursor(0, 0);
  display.print("SPEKTRAL NABIZ | ZETA");
  display.setCursor(0, 12);
  display.print("STATUS: "); display.print(deviceStatus);
  display.setCursor(0, 23);
  display.print("WIFI: "); display.print(WiFi.status() == WL_CONNECTED ? "CONNECTED" : "OFFLINE");
  display.setCursor(0, 34);
  display.print("PKT: "); display.print(sequenceNumber);
  display.setCursor(0, 45);
  display.print("ADC: "); display.print(analogRead(ECG_PIN));
  display.setCursor(75, 45);
  display.print("DROP:"); display.print(droppedPacketCount);
  for (size_t i = 1; i < 128; i++) {
    const int y1 = 61 - map(waveform[(waveformIndex + i - 1) % 128], 0, 4095, 0, 12);
    const int y2 = 61 - map(waveform[(waveformIndex + i) % 128], 0, 4095, 0, 12);
    display.drawLine(i - 1, y1, i, y2, SSD1306_WHITE);
  }
  display.display();
}

// Highest-priority sensor task. It never performs network operations or OLED I/O.
void sampleTask(void *parameter) {
  (void)parameter;
  ECGPacket current{};
  size_t index = 0;
  TickType_t lastWake = xTaskGetTickCount();
  TickType_t interval = pdMS_TO_TICKS(SAMPLE_PERIOD_MS);
  if (interval < 1) interval = 1;

  for (;;) {
    vTaskDelayUntil(&lastWake, interval);
    current.samples[index++] = (uint16_t)analogRead(ECG_PIN);
    if (USE_LEAD_OFF_PINS) {
      current.leadOff = digitalRead(LO_PLUS_PIN) || digitalRead(LO_MINUS_PIN);
    }
    if (index >= PACKET_SAMPLES) {
      if (xQueueSend(packetQueue, &current, 0) != pdPASS) {
        ECGPacket discarded;
        xQueueReceive(packetQueue, &discarded, 0);  // keep the newest data during a long outage
        if (xQueueSend(packetQueue, &current, 0) != pdPASS) {
          ++droppedPacketCount;
        } else {
          ++droppedPacketCount;
        }
      }
      index = 0;
      current.leadOff = false;
    }
  }
}

bool waitForClock(uint32_t timeoutMs = 15000) {
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  const uint32_t started = millis();
  time_t now = time(nullptr);
  while (now < 1700000000 && millis() - started < timeoutMs) {
    drawStatus();
    delay(250);
    now = time(nullptr);
  }
  if (now >= 1700000000 && sequenceNumber == 0) sequenceNumber = (uint32_t)now;
  return now >= 1700000000;
}

bool firebaseSignIn() {
  if (WiFi.status() != WL_CONNECTED) return false;
  lastAuthAttemptMs = millis();
  HTTPClient http;
  const String url = String("https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=") + FIREBASE_API_KEY;
  JsonDocument request;
  request["email"] = DEVICE_EMAIL;
  request["password"] = DEVICE_PASSWORD;
  request["returnSecureToken"] = true;
  String body;
  serializeJson(request, body);
  http.setTimeout(12000);
  if (!http.begin(secureClient, url)) return false;
  http.addHeader("Content-Type", "application/json");
  const int status = http.POST(body);
  const String responseBody = http.getString();
  http.end();
  if (status < 200 || status >= 300) {
    Serial.printf("Firebase sign-in failed: HTTP %d\n", status);
    deviceStatus = "AUTH ERROR";
    return false;
  }
  JsonDocument response;
  if (deserializeJson(response, responseBody)) return false;
  idToken = response["idToken"].as<String>();
  refreshToken = response["refreshToken"].as<String>();
  if (idToken.isEmpty() || refreshToken.isEmpty()) return false;
  tokenRefreshAt = millis() + 3000000UL;
  deviceStatus = "AUTH OK";
  return true;
}

bool refreshFirebaseToken() {
  if (refreshToken.isEmpty() || WiFi.status() != WL_CONNECTED) return firebaseSignIn();
  HTTPClient http;
  const String url = String("https://securetoken.googleapis.com/v1/token?key=") + FIREBASE_API_KEY;
  String body = "grant_type=refresh_token&refresh_token=" + refreshToken;
  http.setTimeout(12000);
  if (!http.begin(secureClient, url)) return false;
  http.addHeader("Content-Type", "application/x-www-form-urlencoded");
  const int status = http.POST(body);
  const String responseBody = http.getString();
  http.end();
  if (status < 200 || status >= 300) {
    idToken = "";
    deviceStatus = "TOKEN ERROR";
    return firebaseSignIn();
  }
  JsonDocument response;
  if (deserializeJson(response, responseBody)) return false;
  idToken = response["id_token"].as<String>();
  refreshToken = response["refresh_token"].as<String>();
  tokenRefreshAt = millis() + 3000000UL;
  deviceStatus = "AUTH OK";
  return !idToken.isEmpty();
}

bool firebasePatchJson(const String &path, const String &json) {
  NetworkClientSecure requestClient;
  requestClient.useBuiltinCACertBundle();
  HTTPClient http;
  const String url = trimSlashes(String(FIREBASE_DB_URL)) + path + "?auth=" + idToken;
  http.setTimeout(12000);
  if (!http.begin(requestClient, url)) return false;
  http.addHeader("Content-Type", "application/json");
  const int status = http.sendRequest("PATCH", (uint8_t *)json.c_str(), json.length());
  const String responseBody = http.getString();
  http.end();
  if (status < 200 || status >= 300) {
    Serial.printf("RTDB PATCH failed: HTTP %d %s\n", status, responseBody.c_str());
    if (status == 401 || status == 403) { idToken = ""; lastAuthAttemptMs = 0; }
    return false;
  }
  return true;
}

bool firebaseDelete(const String &path) {
  NetworkClientSecure requestClient;
  requestClient.useBuiltinCACertBundle();
  HTTPClient http;
  const String url = trimSlashes(String(FIREBASE_DB_URL)) + path + "?auth=" + idToken;
  http.setTimeout(8000);
  if (!http.begin(requestClient, url)) return false;
  const int status = http.sendRequest("DELETE");
  http.end();
  if (status == 401 || status == 403) { idToken = ""; lastAuthAttemptMs = 0; }
  return status >= 200 && status < 300;
}

bool uploadPacket(const ECGPacket &captured) {
  if (WiFi.status() != WL_CONNECTED || idToken.isEmpty()) return false;
  if ((int32_t)(millis() - tokenRefreshAt) >= 0 && !refreshFirebaseToken()) return false;
  if (time(nullptr) < 1700000000) {
    deviceStatus = "WAIT CLOCK";
    return false;
  }

  JsonDocument packetJson;
  const uint32_t seq = ++sequenceNumber;
  packetJson["fs"] = SAMPLE_RATE_HZ;
  packetJson["seq"] = seq;
  packetJson["timestamp"] = (uint32_t)time(nullptr);
  packetJson["device"] = "esp32-ad8232";
  packetJson["lead_off"] = captured.leadOff;
  JsonArray samples = packetJson["samples"].to<JsonArray>();
  for (size_t i = 0; i < PACKET_SAMPLES; i++) samples.add(captured.samples[i]);

  // One atomic PATCH writes both the latest pointer and an immutable sequence packet.
  JsonDocument update;
  update["son_veri"].set(packetJson);
  update["packets"][String(seq)].set(packetJson);
  String json;
  serializeJson(update, json);
  const String basePath = String("/device_streams/") + GROUP_ID;
  if (!firebasePatchJson(basePath + ".json", json)) {
    deviceStatus = "UPLOAD ERROR";
    return false;
  }

  // Remove one old packet every 30 uploads; this bounds the database history.
  if (seq > HISTORY_PACKETS && (seq % 30UL) == 0) {
    firebaseDelete(basePath + "/packets/" + String(seq - HISTORY_PACKETS) + ".json");
  }
  deviceStatus = "STREAM LIVE";
  Serial.printf("Packet %lu uploaded (%u samples)\n", (unsigned long)seq, (unsigned)PACKET_SAMPLES);
  return true;
}

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  deviceStatus = "WIFI CONNECT";
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  const uint32_t started = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - started < 20000) {
    drawStatus();
    delay(250);
  }
  if (WiFi.status() == WL_CONNECTED) {
    deviceStatus = "WIFI OK";
    Serial.print("WiFi IP: "); Serial.println(WiFi.localIP());
    waitForClock();
    if (idToken.isEmpty()) firebaseSignIn();
  } else {
    deviceStatus = "WIFI OFFLINE";
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(ECG_PIN, INPUT);
  if (USE_LEAD_OFF_PINS) { pinMode(LO_PLUS_PIN, INPUT); pinMode(LO_MINUS_PIN, INPUT); }
  analogReadResolution(12);
  analogSetPinAttenuation(ECG_PIN, ADC_11db);
  Wire.begin(OLED_SDA, OLED_SCL);
  oledReady = display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS);
  if (!oledReady) Serial.println("OLED not found; continuing without display.");
  else { display.clearDisplay(); display.display(); }

  if (!validGroupId()) {
    deviceStatus = "BAD GROUP ID";
    Serial.println("GROUP_ID must use letters, digits, _ or - only.");
    while (true) { drawStatus(); delay(1000); }
  }

  packetQueue = xQueueCreate(PACKET_QUEUE_LENGTH, sizeof(ECGPacket));
  if (packetQueue == nullptr) {
    deviceStatus = "QUEUE ERROR";
    Serial.println("Could not allocate ECG packet queue.");
    while (true) { drawStatus(); delay(1000); }
  }
  // Run sampling at higher priority than loopTask; Wi-Fi work cannot block it.
  const BaseType_t taskResult = xTaskCreatePinnedToCore(sampleTask, "ECGSampler", 4096, nullptr, 3, nullptr, 1);
  if (taskResult != pdPASS) {
    deviceStatus = "TASK ERROR";
    Serial.println("Could not start ECG sampling task.");
    while (true) { drawStatus(); delay(1000); }
  }

  secureClient.useBuiltinCACertBundle();
  connectWiFi();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) connectWiFi();
  if (WiFi.status() == WL_CONNECTED && idToken.isEmpty() &&
      (lastAuthAttemptMs == 0 || millis() - lastAuthAttemptMs > 15000UL)) {
    waitForClock();
    firebaseSignIn();
  }

  if (!hasPendingPacket && WiFi.status() == WL_CONNECTED && !idToken.isEmpty()) {
    hasPendingPacket = xQueueReceive(packetQueue, &pendingPacket, 0) == pdPASS;
  }
  if (hasPendingPacket && WiFi.status() == WL_CONNECTED && !idToken.isEmpty()) {
    for (size_t i = 0; i < PACKET_SAMPLES; i++) {
      waveform[waveformIndex] = pendingPacket.samples[i];
      waveformIndex = (waveformIndex + 1) % 128;
    }
    if (uploadPacket(pendingPacket)) hasPendingPacket = false;
    else delay(250);  // keep this packet until auth/network is restored
  }
  drawStatus();
  delay(5);
}
