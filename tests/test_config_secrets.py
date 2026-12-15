import unittest
from unittest.mock import patch

import config


class ConfigSecretTests(unittest.TestCase):
    def test_placeholder_values_are_treated_as_unconfigured(self):
        with patch.object(config, "_secret_value", return_value="YOUR_ELEVENLABS_API_KEY"):
            self.assertEqual(config.secret("ELEVENLABS_API_KEY"), "")
        with patch.object(config, "_secret_value", return_value="GENERATE_A_LONG_RANDOM_SECRET"):
            self.assertEqual(config.secret("AUTH_SIGNING_SECRET"), "")

    def test_real_secret_value_is_preserved(self):
        value = "a-secure-configured-secret-value-0123456789"
        with patch.object(config, "_secret_value", return_value=value):
            self.assertEqual(config.secret("AUTH_SIGNING_SECRET"), value)


if __name__ == "__main__":
    unittest.main()
