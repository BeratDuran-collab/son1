import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "firmware" / "esp32_ad8232_oled_firebase.ino"
FIRMWARE_PRESENT = FIRMWARE.is_file()


class FirmwareContractTests(unittest.TestCase):
    @unittest.skipUnless(FIRMWARE_PRESENT, "Firmware is intentionally not modified or included in this site-only change.")
    def test_firmware_uses_sensor_sampling_and_separate_firebase_task(self):
        source = FIRMWARE.read_text(encoding="utf-8")
        self.assertIn("const int SAMPLE_RATE = 100;", source)
        self.assertIn("void samplingTask(", source)
        self.assertIn("void firebaseTask(", source)
        self.assertIn("xTaskCreatePinnedToCore(", source)
        self.assertIn("Firebase.RTDB.setJSON(", source)
        self.assertIn('"/devices/ESP32_01/live"', source)
        self.assertNotIn("setInsecure()", source)

    @unittest.skipUnless(FIRMWARE_PRESENT, "Firmware is intentionally not modified or included in this site-only change.")
    def test_firmware_credentials_are_external_and_ignored_by_git(self):
        source = FIRMWARE.read_text(encoding="utf-8")
        example = (ROOT / "firmware" / "secrets.h.example").read_text(encoding="utf-8")
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn('#include "secrets.h"', source)
        self.assertIn("SN_WIFI_PASSWORD", source)
        self.assertIn("YOUR_DEVICE_FIREBASE_PASSWORD", example)
        self.assertIn("firmware/secrets.h", ignore)
        self.assertNotIn("AIza", source)
        self.assertNotIn("@gmail.com", source)

    def test_database_rules_restrict_user_data_and_live_device_stream(self):
        rules = json.loads((ROOT / "firebase_database.rules.json").read_text(encoding="utf-8"))["rules"]
        self.assertIs(rules[".read"], False)
        self.assertIs(rules[".write"], False)
        self.assertEqual(rules["users"]["$uid"][".read"], "auth != null && auth.uid === $uid")
        self.assertEqual(rules["users"]["$uid"][".write"], "auth != null && auth.uid === $uid")
        self.assertIn("device_accounts", rules["devices"]["ESP32_01"][".write"])
        self.assertIn("project_members", rules["devices"]["ESP32_01"][".read"])


if __name__ == "__main__":
    unittest.main()
