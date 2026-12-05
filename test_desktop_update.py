import base64
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import desktop_update

try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
except ImportError:
    serialization = None
    Ed25519PrivateKey = None


class DesktopUpdateTests(unittest.TestCase):
    def test_versions_are_compared_numerically(self):
        self.assertEqual(desktop_update._compare_versions("1.10.0", "1.9.9"), 1)
        self.assertEqual(desktop_update._compare_versions("1.2", "1.2.0"), 0)
        self.assertEqual(desktop_update._compare_versions("1.2.0", "1.2.1"), -1)

    @unittest.skipIf(Ed25519PrivateKey is None, "cryptography is required")
    def test_manifest_signature_and_application_identity_are_checked(self):
        private_key = Ed25519PrivateKey.generate()
        public_pem = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        manifest = {
            "appKey": desktop_update.APP_KEY,
            "version": "1.0.1",
            "releaseNotes": "Mise à jour",
            "fileName": "BKDStock.exe",
            "fileSize": 12,
            "sha256": "b" * 64,
            "downloadPath": "/api/storage/objects/123?downloadName=BKDStock.exe",
            "releasedAt": "2026-12-05T00:00:00.000Z",
        }
        canonical = json.dumps(
            manifest,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        signature = base64.b64encode(private_key.sign(canonical)).decode("ascii")

        with tempfile.NamedTemporaryFile() as key_file:
            key_file.write(public_pem)
            key_file.flush()
            with patch.object(desktop_update, "_public_key_path", return_value=key_file.name):
                desktop_update._verify_manifest(manifest, signature, "1.0.0")
                with self.assertRaises(desktop_update.UpdateError):
                    desktop_update._verify_manifest(manifest, signature, "1.0.1")
                tampered = dict(manifest, releaseNotes="texte modifié")
                with self.assertRaises(desktop_update.UpdateError):
                    desktop_update._verify_manifest(tampered, signature, "1.0.0")
                wrong_app = dict(manifest, appKey="medanic-driving-school")
                with self.assertRaises(desktop_update.UpdateError):
                    desktop_update._verify_manifest(wrong_app, signature, "1.0.0")

    def test_pilot_code_is_saved_separately_from_stock_database(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"APPDATA": directory}):
                desktop_update.save_pilot_code("test-code")
                self.assertEqual(desktop_update.load_pilot_code(), "test-code")
                desktop_update.save_pilot_code("")
                self.assertEqual(desktop_update.load_pilot_code(), "")


if __name__ == "__main__":
    unittest.main()
