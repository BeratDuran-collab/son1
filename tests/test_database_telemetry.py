from unittest import TestCase
from unittest.mock import patch

from database import fetch_group_packets


class FakeResponse:
    status_code = 200

    def json(self):
        return {
            "1760000005": {"seq": 5, "timestamp": 1760000005, "fs": 250, "samples": [5]},
            "1760000004": {"seq": 4, "timestamp": 1760000004, "fs": 250, "samples": [4]},
        }


class TelemetryQueryTests(TestCase):
    @patch("database.requests.get", return_value=FakeResponse())
    def test_packet_query_uses_index_and_returns_sorted_new_rows(self, request_get):
        packets, status, live = fetch_group_packets(
            "group1", "uid-1", "token-1", after_seq=3, max_packets=200,
        )
        self.assertTrue(live)
        self.assertEqual(status, "Firebase bağlantısı aktif")
        self.assertEqual([row["seq"] for row in packets], [4, 5])
        params = request_get.call_args.kwargs["params"]
        self.assertEqual(params["orderBy"], '"seq"')
        self.assertEqual(params["startAt"], "4")
        self.assertEqual(params["limitToFirst"], 200)


if __name__ == "__main__":
    import unittest
    unittest.main()
