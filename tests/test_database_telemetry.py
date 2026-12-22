from unittest import TestCase
from unittest.mock import patch

from database import fetch_group_packets


class FakeResponse:
    status_code = 200

    def json(self):
        return {
            "seq": 5,
            "timestamp": 1760000005,
            "fs": 100,
            "samples": [1614, 1597, 1726],
        }


class TelemetryQueryTests(TestCase):
    @patch("database.requests.get", return_value=FakeResponse())
    def test_fetches_current_esp32_live_packet(self, request_get):
        packets, status, live = fetch_group_packets(
            "grup1", "uid-1", "token-1", after_seq=4, max_packets=200,
        )
        self.assertTrue(live)
        self.assertEqual(status, "Firebase bağlantısı aktif")
        self.assertEqual(len(packets), 1)
        self.assertEqual(packets[0]["seq"], 5)
        self.assertEqual(packets[0]["fs"], 100)
        self.assertEqual(packets[0]["samples"], [1614, 1597, 1726])
        request_url = request_get.call_args.args[0]
        self.assertTrue(request_url.endswith("/devices/ESP32_01/live.json"))
        self.assertEqual(request_get.call_args.kwargs["params"], {"auth": "token-1"})

    @patch("database.requests.get", return_value=FakeResponse())
    def test_does_not_return_already_seen_sequence(self, request_get):
        packets, status, live = fetch_group_packets(
            "grup1", "uid-1", "token-1", after_seq=5,
        )
        self.assertTrue(live)
        self.assertEqual(status, "Yeni EKG paketi bekleniyor")
        self.assertEqual(packets, [])


if __name__ == "__main__":
    import unittest
    unittest.main()
