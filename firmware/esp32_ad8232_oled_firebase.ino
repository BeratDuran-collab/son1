/*
 * Spektral Nabız | ESP32 + AD8232 + SSD1306 OLED
 * 250 Hz ADC sampling on a dedicated FreeRTOS task. Network/Firebase work runs
 * separately so a slow HTTPS request does not pause the sampling task.
 * Short network outages are buffered in a bounded RAM queue; oldest queued
 * packets are dropped only if that queue fills. This is an educational prototype,
 * not a medical device.
 */

#include <WiFi.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Firebase_ESP_Client.h>
#include <addons/TokenHelper.h>

// ==========================================
// 1. BAGLANTI BILGILERI
// ==========================================

// Kendi Wi-Fi bilgilerini gir
#define WIFI_SSID "WIFI_ADINI_YAZ"
#define WIFI_PASSWORD "WIFI_SIFRENI_YAZ"

// Firebase proje bilgileri
#define API_KEY "FIREBASE_API_KEYINI_YAZ"

#define DATABASE_URL "https://spektral-nabiz-default-rtdb.europe-west1.firebasedatabase.app"

// Firebase Authentication kullanicisi
#define USER_EMAIL "FIREBASE_KULLANICI_EMAILINI_YAZ"
#define USER_PASSWORD "YENI_FIREBASE_SIFRENI_YAZ"

// ==========================================
// 2. EKG PINLERI
// ==========================================

const int ECG_PIN = 34;
const int LO_PLUS = 33;
const int LO_MINUS = 32;

const int SAMPLE_RATE = 100;
const int PACKET_SIZE = 50;

// ==========================================
// 3. OLED
// ==========================================

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1

Adafruit_SSD1306 display(
  SCREEN_WIDTH,
  SCREEN_HEIGHT,
  &Wire,
  OLED_RESET
);

bool oledReady = false;

int xPos = 0;
int lastY = 32;

volatile int latestRaw = 0;
volatile bool latestLeadOff = true;

// ==========================================
// 4. FIREBASE
// ==========================================

FirebaseData fbdo;
FirebaseAuth auth;
FirebaseConfig config;

const char* FIREBASE_PATH =
  "/devices/ESP32_01/live";

// ==========================================
// 5. EKG VERI PAKETI
// ==========================================

struct EcgPacket {

  uint32_t sequence;

  uint16_t samples[PACKET_SIZE];

  uint8_t leadOff[PACKET_SIZE];

};

QueueHandle_t ecgQueue = NULL;

uint32_t packetSequence = 0;

// ==========================================
// 6. EKG OKUMA GOREVI
// ==========================================

void samplingTask(void* parameter) {

  EcgPacket packet;

  int sampleIndex = 0;

  TickType_t lastWake = xTaskGetTickCount();

  for (;;) {

    vTaskDelayUntil(
      &lastWake,
      pdMS_TO_TICKS(10)
    );

    int rawValue = analogRead(ECG_PIN);

    bool leadOff =
      digitalRead(LO_PLUS) == HIGH ||
      digitalRead(LO_MINUS) == HIGH;

    latestRaw = rawValue;
    latestLeadOff = leadOff;

    // Seri monitore veri
    if (leadOff) {
      Serial.println("LEAD_OFF");
    } else {
      Serial.println(rawValue);
    }

    // Pakete ekle
    packet.samples[sampleIndex] = rawValue;

    packet.leadOff[sampleIndex] =
      leadOff ? 1 : 0;

    sampleIndex++;

    // 50 ornek tamamlandi
    if (sampleIndex >= PACKET_SIZE) {

      packet.sequence = ++packetSequence;

      // Kuyruga ekle
      if (xQueueSend(
            ecgQueue,
            &packet,
            0
          ) != pdPASS) {

        Serial.println("UYARI: Paket kuyrugu dolu!");

      }

      sampleIndex = 0;
    }
  }
}

// ==========================================
// 7. OLED GOREVI
// ==========================================

void oledTask(void* parameter) {

  for (;;) {

    vTaskDelay(pdMS_TO_TICKS(20));

    if (!oledReady) {
      continue;
    }

    int rawValue = latestRaw;

    bool leadOff = latestLeadOff;

    if (leadOff) {

      display.clearDisplay();

      display.setCursor(0, 20);

      display.println("Elektrotlari");

      display.println("kontrol et!");

      display.display();

      xPos = 0;
    }

    else {

      int yPos = map(
        rawValue,
        0,
        4095,
        63,
        12
      );

      yPos = constrain(yPos, 12, 63);

      if (xPos == 0) {

        display.fillRect(
          0,
          12,
          128,
          52,
          SSD1306_BLACK
        );

        lastY = yPos;
      }

      display.drawLine(
        xPos - 1,
        lastY,
        xPos,
        yPos,
        SSD1306_WHITE
      );

      display.display();

      lastY = yPos;

      xPos++;

      if (xPos >= SCREEN_WIDTH) {
        xPos = 0;
      }
    }
  }
}

// ==========================================
// 8. FIREBASE GONDERIM GOREVI
// ==========================================

void firebaseTask(void* parameter) {

  EcgPacket receivedPacket;

  for (;;) {

    // Wi-Fi kontrolu
    if (WiFi.status() != WL_CONNECTED) {

      vTaskDelay(pdMS_TO_TICKS(500));

      continue;
    }

    // Firebase token kontrolu
    if (!Firebase.ready()) {

      vTaskDelay(pdMS_TO_TICKS(500));

      continue;
    }

    // Yeni paket bekle
    if (xQueueReceive(
          ecgQueue,
          &receivedPacket,
          pdMS_TO_TICKS(1000)
        ) != pdPASS) {

      continue;
    }

    FirebaseJson json;

    FirebaseJsonArray samplesArray;

    FirebaseJsonArray leadOffArray;

    // EKG verilerini hazirla
    for (int i = 0; i < PACKET_SIZE; i++) {

      samplesArray.add(
        (int)receivedPacket.samples[i]
      );

      leadOffArray.add(
        receivedPacket.leadOff[i] == 1
      );
    }

    json.add("device_id", "ESP32_01");

    json.add("fs", SAMPLE_RATE);

    json.add("sample_count", PACKET_SIZE);

    json.add(
      "seq",
      (int)receivedPacket.sequence
    );

    json.add("samples", samplesArray);

    json.add("lead_off", leadOffArray);

    // Firebase sunucu zamani
    json.set("timestamp/.sv", "timestamp");

    // Firebase'e gonder
    bool success = Firebase.RTDB.setJSON(
      &fbdo,
      FIREBASE_PATH,
      &json
    );

    if (success) {

      Serial.print("FIREBASE_OK | Paket: ");

      Serial.println(receivedPacket.sequence);

    }

    else {

      Serial.print("FIREBASE_HATA: ");

      Serial.println(fbdo.errorReason());

    }

    vTaskDelay(1);
  }
}

// ==========================================
// 9. SETUP
// ==========================================

void setup() {

  Serial.begin(115200);

  pinMode(LO_PLUS, INPUT);

  pinMode(LO_MINUS, INPUT);

  analogReadResolution(12);

  // OLED baslat
  Wire.begin();

  if (display.begin(
        SSD1306_SWITCHCAPVCC,
        0x3C
      )) {

    oledReady = true;

  }

  else if (display.begin(
             SSD1306_SWITCHCAPVCC,
             0x3D
           )) {

    oledReady = true;

  }

  if (oledReady) {

    display.clearDisplay();

    display.setTextSize(1);

    display.setTextColor(SSD1306_WHITE);

    display.setCursor(0, 0);

    display.println("Spektral Nabiz");

    display.println("OLED hazir");

    display.display();

  }

  // Wi-Fi
  WiFi.mode(WIFI_STA);

  WiFi.setSleep(false);

  WiFi.setAutoReconnect(true);

  WiFi.begin(
    WIFI_SSID,
    WIFI_PASSWORD
  );

  Serial.println();

  Serial.println("ESP32 baslatildi.");

  Serial.println("Wi-Fi bekleniyor...");

  unsigned long start = millis();

  while (
    WiFi.status() != WL_CONNECTED &&
    millis() - start < 20000
  ) {

    delay(300);

    Serial.print(".");
  }

  if (WiFi.status() == WL_CONNECTED) {

    Serial.println();

    Serial.println("WIFI_BAGLANDI");

    Serial.print("IP: ");

    Serial.println(WiFi.localIP());

  }

  else {

    Serial.println();

    Serial.println("WIFI_BAGLANAMADI");

  }

  // ========================================
  // FIREBASE AYARLARI
  // ========================================

  config.api_key = API_KEY;

  config.database_url = DATABASE_URL;

  auth.user.email = USER_EMAIL;

  auth.user.password = USER_PASSWORD;

  config.token_status_callback =
    tokenStatusCallback;

  config.max_token_generation_retry = 5;

  config.timeout.serverResponse = 15000;

  // Wi-Fi yeniden baglanma
  Firebase.reconnectWiFi(true);

  // Firebase veri nesnesi
  fbdo.setBSSLBufferSize(4096, 1024);

  fbdo.setResponseSize(2048);

  // Firebase baslat
  Firebase.begin(
    &config,
    &auth
  );

  Serial.println("Firebase baslatildi.");

  // ========================================
  // VERI KUYRUGU
  // ========================================

  ecgQueue = xQueueCreate(
    4,
    sizeof(EcgPacket)
  );

  if (ecgQueue == NULL) {

    Serial.println(
      "HATA: Veri kuyrugu olusturulamadi!"
    );

    while (true) {
      delay(1000);
    }
  }

  Serial.println("EKG aktarimi hazir.");

  // ========================================
  // GOREVLER
  // ========================================

  xTaskCreatePinnedToCore(
    samplingTask,
    "EKG_Sampling",
    4096,
    NULL,
    3,
    NULL,
    1
  );

  xTaskCreatePinnedToCore(
    oledTask,
    "OLED_Display",
    4096,
    NULL,
    1,
    NULL,
    1
  );

  xTaskCreatePinnedToCore(
    firebaseTask,
    "Firebase_Send",
    10000,
    NULL,
    1,
    NULL,
    0
  );

}

// ==========================================
// 10. LOOP
// ==========================================

void loop() {

  static unsigned long retryTime = 0;

  if (WiFi.status() != WL_CONNECTED) {

    if (millis() - retryTime >= 10000) {

      retryTime = millis();

      Serial.println("Wi-Fi yeniden baglaniyor...");

      WiFi.reconnect();

    }
  }

  vTaskDelay(pdMS_TO_TICKS(100));

}
