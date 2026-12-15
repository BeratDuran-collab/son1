import unittest
import numpy as np

from ecg_processing import analyze_ecg_signal, parse_samples


class ECGProcessingTests(unittest.TestCase):
    def test_flat_signal_is_rejected(self):
        result = analyze_ecg_signal(np.ones(1000), 100)
        self.assertFalse(result["is_valid"])
        self.assertIsNone(result["bpm"])

    def test_sample_parser_handles_firebase_shapes(self):
        values = parse_samples({"2": 3, "0": 1, "1": 2, "bad": "x"})
        self.assertEqual(values.tolist(), [1.0, 2.0, 3.0])


if __name__ == "__main__":
    unittest.main()
