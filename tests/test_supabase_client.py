"""A valódi supabase-py SDK HTTP-szerződésének offline ellenőrzése."""
import json
import time
import unittest
from unittest.mock import patch

import httpx
from supabase import create_client

import auth
from database import Database


class ClientContractTests(unittest.TestCase):
    def test_signup_metadata_and_token_are_used_by_the_official_client(self):
        uid = "33333333-3333-4333-8333-333333333333"
        metadata = {"display_name": "Új Tanuló"}
        received_signup = []

        def handle(request):
            self.assertEqual(request.headers["apikey"], "sb_publishable_test")
            if request.url.path.endswith("/signup"):
                body = json.loads(request.content)
                self.assertEqual(body["email"], "uj@example.com")
                self.assertEqual(body["password"], "synthetic-password")
                self.assertEqual(body["data"], metadata)
                received_signup.append(body["data"])
                return httpx.Response(200, json={
                    "access_token": "signup-user-token", "token_type": "bearer", "expires_in": 3600,
                    "expires_at": int(time.time()) + 3600, "refresh_token": "signup-refresh-token",
                    "user": {"id": uid, "aud": "authenticated", "role": "authenticated",
                             "app_metadata": {}, "user_metadata": metadata, "email": "uj@example.com",
                             "created_at": "2026-01-01T00:00:00Z"}})
            self.assertEqual(request.headers["authorization"], "Bearer signup-user-token")
            if request.method == "POST":
                body = json.loads(request.content)
                self.assertEqual(body["user_id"], uid)
                self.assertNotIn("display_name", body)
                return httpx.Response(201, json=[body])
            self.assertEqual(request.url.params["user_id"], "eq." + uid)
            return httpx.Response(200, json=[])

        with httpx.Client(transport=httpx.MockTransport(handle)) as http:
            def factory(url, key, options):
                options.httpx_client = http
                return create_client(url, key, options=options)
            with patch("auth.create_client", side_effect=factory):
                client = auth.new_client("https://example.supabase.co", "sb_publishable_test")
            result = client.auth.sign_up({"email": "uj@example.com", "password": "synthetic-password",
                                          "options": {"data": metadata}})
            self.assertEqual(result.user.user_metadata, metadata)
            self.assertIsNotNone(result.session)
            self.assertEqual(result.session.user.id, uid)
            db = Database(client, result.session.user.id)
            db.init()
            self.assertFalse(db.stats())
            self.assertFalse(db.learned("essays"))
            self.assertFalse(db.learned("chapters"))
            db.record(1, True, "Kvíz", "A")
        self.assertEqual(received_signup, [metadata])

    def test_auth_refresh_and_postgrest_use_the_current_user_token(self):
        calls = []
        current_token = ["initial-user-token"]
        uid = "11111111-1111-4111-8111-111111111111"

        def handle(request):
            calls.append(request)
            if request.url.path.endswith("/token"):
                body = json.loads(request.content)
                if request.url.params["grant_type"] == "password":
                    self.assertEqual(body["email"], "a@example.com")
                else:
                    self.assertEqual(body["refresh_token"], "refresh-token")
                    current_token[0] = "refreshed-user-token"
                return httpx.Response(200, json={
                    "access_token": current_token[0], "token_type": "bearer", "expires_in": 3600,
                    "expires_at": int(time.time()) + 3600, "refresh_token": "refresh-token",
                    "user": {"id": uid, "aud": "authenticated", "role": "authenticated",
                             "app_metadata": {}, "user_metadata": {},
                             "email": "a@example.com", "created_at": "2026-01-01T00:00:00Z"}})
            if request.url.path.endswith("/logout"):
                return httpx.Response(204)
            self.assertEqual(request.headers["authorization"], "Bearer " + current_token[0])
            self.assertEqual(request.headers["apikey"], "sb_publishable_test")
            if request.method == "POST":
                body = json.loads(request.content)
                self.assertEqual(body["user_id"], uid)
                self.assertIn("resolution=ignore-duplicates", request.headers["prefer"])
                return httpx.Response(201, json=[body])
            return httpx.Response(200, json=[])

        with httpx.Client(transport=httpx.MockTransport(handle)) as http:
            def factory(url, key, options):
                options.httpx_client = http
                return create_client(url, key, options=options)
            with patch("auth.create_client", side_effect=factory):
                client = auth.new_client("https://example.supabase.co", "sb_publishable_test")
            signed_in = client.auth.sign_in_with_password({"email": "a@example.com", "password": "synthetic-password"})
            db = Database(client, signed_in.user.id)
            db.init()
            db.record(1, True, "Kvíz", "A")
            client.auth.refresh_session(signed_in.session.refresh_token)
            db.init()
            client.auth.sign_out(options={"scope": "local"})
        self.assertTrue(any(r.url.params.get("grant_type") == "refresh_token" for r in calls))


if __name__ == "__main__":
    unittest.main()
