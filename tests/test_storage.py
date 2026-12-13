import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import auth
import storage
from database import Database
from migrate_sqlite import read_legacy
from tests.test_app import Backend, USER_A


class StorageTests(unittest.TestCase):
    def test_legacy_readonly_import_and_inconsistency_detection(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.sqlite3"
            with patch.object(storage, "DB", path):
                storage.init()
                storage.record(1, False, "Kártyák • tudtam / nem tudtam", "önértékelés")
                storage.record(1, True, "Kvíz • feleletválasztós", "A")
                storage.mark("essays", 2, True)
                storage.mark("chapters", 3, False)
                before = path.read_bytes()
                payload, digest = read_legacy(path)
                self.assertEqual(before, path.read_bytes())
                self.assertEqual([r["success"] for r in payload["attempts"]], [False, True])
                self.assertTrue(payload["essays"][0]["learned"])
                self.assertEqual(len(digest), 64)
                self.assertTrue(payload["attempts"][0]["created_at"].endswith("+00:00"))
                self.assertEqual(read_legacy(path)[1], digest)
                with storage.connect() as conn:
                    conn.execute("UPDATE question_progress SET attempts=999")
                with self.assertRaises(ValueError):
                    read_legacy(path)

    def test_pagination_csv_and_retry_payload_mismatch(self):
        backend = Backend()
        client = backend.new_client()
        client.sign_in_with_password({"email": "a@example.com", "password": "test-password"})
        db = Database(client, USER_A)
        for i in range(1001):
            db.record(1, bool(i % 2), "Kvíz", "árvíztűrő", attempt_id=str(i))
        db.init()
        self.assertEqual(len(db.history()), 1001)
        self.assertEqual(db.stats()[1]["wrong_count"], 501)
        exported = db.export_csv().decode("utf-8-sig")
        self.assertEqual(len(exported.splitlines()), 1002)
        self.assertIn("árvíztűrő", exported)
        db.record(1, False, "Kvíz", "árvíztűrő", attempt_id="0")
        from database import DatabaseError
        with self.assertRaises(DatabaseError):
            db.record(1, True, "Kvíz", "árvíztűrő", attempt_id="0")
        self.assertEqual(len(backend.rows["attempts"]), 1001)

    def test_service_keys_rejected_anon_and_publishable_allowed(self):
        def jwt(role):
            return "header." + base64.urlsafe_b64encode(json.dumps({"role": role}).encode()).decode().rstrip("=") + ".signature"
        for key in ("sb_secret_test", jwt("service_role"), "bad-key"):
            with self.assertRaises(auth.ConfigurationError):
                auth.validate_config("https://example.supabase.co", key)
        for key in ("sb_publishable_test", jwt("anon")):
            auth.validate_config("https://example.supabase.co", key)

    def test_new_clients_have_separate_auth_storage(self):
        a = auth.new_client("https://example.supabase.co", "sb_publishable_test")
        b = auth.new_client("https://example.supabase.co", "sb_publishable_test")
        a.options.storage.set_item("probe", "only-a")
        self.assertIsNone(b.options.storage.get_item("probe"))
        self.assertFalse(a.options.auto_refresh_token)


if __name__ == "__main__":
    unittest.main()
