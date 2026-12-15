import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from sections.experiment import _capture, _empty_run, _publish_zeta_context


class ExperimentDemoTests(unittest.TestCase):
    def test_synthetic_capture_is_labeled_and_does_not_call_firebase(self):
        run = {
            **_empty_run(),
            "running": True,
            "synthetic": True,
            "started_at": time.time() - 1.0,
            "duration_s": 2,
            "fs": 250.0,
            "_synthetic_trace": [float(i) for i in range(500)],
        }
        with patch("sections.experiment.fetch_group_packets") as fetch:
            _capture(run, "uid", "token")
        fetch.assert_not_called()
        self.assertEqual(len(run["samples"]), 250)
        self.assertIn("DEMO", run["connection"])

    def test_empty_run_defaults_to_real_sensor_mode(self):
        run = _empty_run()
        self.assertFalse(run["synthetic"])
        self.assertEqual(run["fs"], 250.0)


    def test_experiment_publishes_only_derived_metrics_to_zeta(self):
        state = {}
        run = {**_empty_run(), "synthetic": True, "connection": "DEMO", "samples": [100.0] * 1000}
        metrics = {"is_valid": True, "hrv_valid": False, "bpm": 72.0, "sdnn_ms": None,
                   "rmssd_ms": None, "duration_s": 4.0, "quality": "test", "measurement_note": "demo"}
        with patch("sections.experiment.st", SimpleNamespace(session_state=state)), \
             patch("sections.experiment.analyze_ecg_signal", return_value=metrics), \
             patch("sections.experiment.recommend", return_value=None), \
             patch("sections.experiment.classify_emotion", return_value={"label": None, "method": "test"}):
            _publish_zeta_context(run, "user-123")
        self.assertTrue(state["zeta_active_analysis"]["synthetic"])
        self.assertTrue(state["zeta_analysis_context"]["is_valid"])
        self.assertNotIn("samples", state["zeta_analysis_context"])
        self.assertEqual(state["zeta_analysis_context"]["bpm"], 72.0)


if __name__ == "__main__":
    unittest.main()
