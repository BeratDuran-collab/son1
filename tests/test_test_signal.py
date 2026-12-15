import unittest

from test_signal import SCENARIOS, generate
from ecg_processing import analyze_ecg_signal


class DemoSignalTests(unittest.TestCase):
    def test_scenarios_are_deterministic_and_have_expected_length(self):
        for scenario in SCENARIOS:
            a = generate(scenario, 100, 10, seed=41)
            b = generate(scenario, 100, 10, seed=41)
            self.assertEqual(len(a), 1000)
            self.assertTrue((a == b).all())

    def test_balanced_trace_produces_demo_rate(self):
        metrics = analyze_ecg_signal(generate("Dengeli", 100, 75), 100)
        self.assertTrue(metrics["is_valid"])
        self.assertAlmostEqual(metrics["bpm"], 72, delta=4)
        self.assertTrue(metrics["hrv_valid"])

    def test_invalid_sampling_rate_is_rejected(self):
        with self.assertRaises(ValueError):
            generate("Dengeli", 10, 10)


if __name__ == "__main__":
    unittest.main()
