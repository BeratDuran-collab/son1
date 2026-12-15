import unittest
from unittest.mock import patch

import auth


class AuthSigningTests(unittest.TestCase):
    def test_public_firebase_api_key_is_not_accepted_as_hmac_secret(self):
        with patch.object(auth, "secret", side_effect=lambda name, default="": {
            "AUTH_SIGNING_SECRET": "",
            "GOOGLE_CLIENT_SECRET": "",
            "GOOGLE_WEB_CLIENT_SECRET": "",
            "FIREBASE_API_KEY": "public-firebase-web-api-key",
        }.get(name, default)):
            with self.assertRaises(RuntimeError):
                auth._sign_key()
            self.assertFalse(auth._verified_signature_matches("uid", "user@example.com", "forged"))

    def test_private_server_secret_is_accepted(self):
        private_secret = "x" * 48
        with patch.object(auth, "secret", side_effect=lambda name, default="":
                          private_secret if name == "AUTH_SIGNING_SECRET" else default):
            self.assertEqual(auth._sign_key(), private_secret.encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
