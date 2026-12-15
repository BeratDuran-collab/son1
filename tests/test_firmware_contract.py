import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FirmwareContractTests(unittest.TestCase):
    def test_firmware_samples_off_the_network_loop_and_writes_packet_history(self):
        source = (ROOT / "firmware" / "esp32_ad8232_oled_firebase.ino").read_text(encoding="utf-8")
        self.assertIn("SAMPLE_RATE_HZ = 250", source)
        self.assertIn("xTaskCreatePinnedToCore(sampleTask", source)
        self.assertIn('sendRequest("PATCH"', source)
        self.assertIn('update["packets"][String(seq)]', source)
        self.assertNotIn("setInsecure()", source)

    def test_database_rules_index_sequence_and_restrict_root_access(self):
        rules = json.loads((ROOT / "firebase_database.rules.json").read_text(encoding="utf-8"))["rules"]
        self.assertIs(rules[".read"], False)
        self.assertIs(rules[".write"], False)
        self.assertEqual(rules["device_streams"]["$group"]["packets"][".indexOn"], ["seq"])
        self.assertIn("project_members", rules["device_streams"]["$group"][".read"])

    def test_firmware_group_matches_app_default(self):
        from config import DEFAULT_GROUP_ID
        source = (ROOT / "firmware" / "esp32_ad8232_oled_firebase.ino").read_text(encoding="utf-8")
        sample = (ROOT / "firmware" / "secrets.h.example").read_text(encoding="utf-8")
        self.assertIn("static const char *GROUP_ID = SN_GROUP_ID;", source)
        self.assertIn(f'SN_GROUP_ID "{DEFAULT_GROUP_ID}"', sample)
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("firmware/secrets.h", ignore)


if __name__ == "__main__":
    unittest.main()
