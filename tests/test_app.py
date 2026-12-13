"""Offline Streamlit-folyamatok. A FakeClient nem valódi Supabase/RLS teszt."""
import json
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from streamlit.testing.v1 import AppTest
from supabase_auth.errors import AuthApiError, AuthWeakPasswordError

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = {q["id"]: q for q in json.loads((ROOT / "data/questions.json").read_text(encoding="utf-8"))}
USER_A = "11111111-1111-4111-8111-111111111111"
USER_B = "22222222-2222-4222-8222-222222222222"


class Backend:
    def __init__(self):
        self.rows = {k: [] for k in ("attempts", "essays", "chapters")}
        self.clients = []
        self.fail_write = False
        self.fail_after_commit = False
        self.accounts = {"a@example.com": (USER_A, {}), "b@example.com": (USER_B, {})}
        self.signup_error = None
        self.signup_session = True
        self.signup_calls = 0

    def new_client(self, *args):
        client = FakeClient(self)
        self.clients.append(client)
        return client


class FakeClient:
    def __init__(self, backend):
        self.backend = backend
        self.auth = self
        self.refreshes = 0
        self.user = None
        self.refresh_error = None

    def sign_in_with_password(self, credentials):
        if credentials["password"] != "test-password" or credentials["email"] not in self.backend.accounts:
            raise AuthApiError("Invalid credentials", 400, "invalid_credentials")
        return self._signed_in(credentials["email"])

    def _signed_in(self, email):
        uid, metadata = self.backend.accounts[email]
        self.user = SimpleNamespace(id=uid, email=email, user_metadata=metadata)
        self.session = SimpleNamespace(user=self.user, expires_at=time.time() + 3600,
                                       refresh_token="fake-refresh", access_token="fake-access")
        return SimpleNamespace(user=self.user, session=self.session)

    def sign_up(self, credentials):
        self.backend.signup_calls += 1
        if self.backend.signup_error:
            raise self.backend.signup_error
        if credentials["email"] in self.backend.accounts:
            raise AuthApiError("User already registered", 422, "user_already_exists")
        self.backend.accounts[credentials["email"]] = (str(uuid4()), credentials["options"]["data"].copy())
        result = self._signed_in(credentials["email"])
        if not self.backend.signup_session:
            result.session = None
        return result

    def refresh_session(self, token):
        self.refreshes += 1
        if self.refresh_error:
            raise self.refresh_error
        self.session.expires_at = time.time() + 3600
        return SimpleNamespace(session=self.session)

    def sign_out(self, options=None):
        self.user = None

    def table(self, name):
        return Query(self, name)

    def rpc(self, name, args):
        return Query(self, name, "rpc")


class Query:
    def __init__(self, client, table, operation="select"):
        self.client, self.name, self.operation = client, table, operation
        self.filters, self.columns, self.start, self.end = {}, "*", 0, 499

    def select(self, columns):
        self.columns = columns
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def order(self, key):
        self.order_key = key
        return self

    def range(self, start, end):
        self.start, self.end = start, end
        return self

    def upsert(self, data, **kwargs):
        self.operation, self.data, self.options = "upsert", data, kwargs
        return self

    def execute(self):
        backend, uid = self.client.backend, self.client.user.id
        if self.operation == "rpc":
            if self.name != "reset_my_progress":
                raise AssertionError(self.name)
            for name in backend.rows:
                backend.rows[name] = [r for r in backend.rows[name] if r["user_id"] != uid]
            return SimpleNamespace(data=None)
        if self.operation == "upsert":
            if backend.fail_write:
                backend.fail_write = False
                raise OSError("offline")
            assert self.data["user_id"] == uid
            data = self.data.copy()
            keys = self.options["on_conflict"].split(",")
            existing = next((r for r in backend.rows[self.name]
                             if all(r[k] == data[k] for k in keys)), None)
            if existing and self.options.get("ignore_duplicates"):
                return SimpleNamespace(data=[])
            if existing:
                existing.update(data)
            else:
                if self.name == "attempts":
                    data.update(sequence=len(backend.rows[self.name]) + 1,
                                created_at="2026-01-01T10:00:00+00:00")
                backend.rows[self.name].append(data)
            if backend.fail_after_commit:
                backend.fail_after_commit = False
                raise OSError("response lost")
            return SimpleNamespace(data=[data])
        rows = [r.copy() for r in backend.rows.get(self.name, []) if r["user_id"] == uid]
        if self.name == "question_progress":
            progress = {}
            for row in backend.rows["attempts"]:
                if row["user_id"] != uid:
                    continue
                p = progress.setdefault(row["qid"], dict(user_id=uid, qid=row["qid"], attempts=0,
                                                        correct_count=0, wrong_count=0))
                p["attempts"] += 1
                p["correct_count"] += row["success"]
                p["wrong_count"] += not row["success"]
                p["mastered"] = row["success"]
                p["last_at"] = row["created_at"]
            rows = list(progress.values())
        rows = [r for r in rows if all(r[k] == v for k, v in self.filters.items())]
        if hasattr(self, "order_key"):
            rows.sort(key=lambda r: r[self.order_key])
        if self.columns != "*":
            rows = [{k: r[k] for k in self.columns.split(",")} for r in rows]
        return SimpleNamespace(data=rows[self.start:self.end + 1])


def button(app, label):
    return next(b for b in app.button if b.label == label)


class AppTests(unittest.TestCase):
    def setUp(self):
        self.backend = Backend()
        self.patches = [patch("auth.read_config", return_value=("https://example.supabase.co", "sb_publishable_test")),
                        patch("auth.new_client", side_effect=self.backend.new_client)]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        self.app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()

    def assert_clean(self, app=None):
        app = app or self.app
        self.assertEqual(len(app.exception), 0, [e.message for e in app.exception])

    def login(self, email="a@example.com", password="test-password", app=None):
        app = app or self.app
        app.text_input(key="login_email").input(email)
        app.text_input(key="login_password").input(password)
        button(app, "Bejelentkezés").click().run()
        self.assert_clean(app)
        return app

    def nav(self, index, app=None):
        app = app or self.app
        radio = app.radio(key="nav")
        radio.set_value(radio.options[index]).run()
        self.assert_clean(app)

    def signup(self, name="Teszt Tanuló", email="uj@example.com", password="test-password",
               confirmation="test-password", app=None):
        app = app or self.app
        app.text_input(key="signup_name").input(name)
        app.text_input(key="signup_email").input(email)
        app.text_input(key="signup_password").input(password)
        app.text_input(key="signup_confirmation").input(confirmation)
        button(app, "Regisztráció").click().run()
        self.assert_clean(app)
        return app

    def game(self):
        self.nav(5)
        self.app.selectbox[0].select("Minden elérhető kérdés").run()
        next(b for b in self.app.button if b.label.startswith("Új kör indítása")).click().run()
        self.assert_clean()

    def answer(self, correct):
        qid = self.app.session_state["current"]
        q = QUESTIONS[qid]
        chosen = q["correct"] if correct else next(i for i in range(len(q["options"])) if i != q["correct"])
        self.app.button(key=f"opt_{qid}_{chosen}").click().run()
        self.assert_clean()

    def test_login_gate_wrong_password_and_logout(self):
        self.assertEqual(len(self.app.radio), 0)
        self.login(password="wrong")
        self.assertTrue(self.app.error)
        self.assertEqual(len(self.app.radio), 0)
        self.assertFalse(self.app.text_input(key="login_password").value)
        self.login()
        self.assertTrue(any("a@example.com" in c.value for c in self.app.caption))
        self.game()
        button(self.app, "Kijelentkezés").click().run()
        self.assertEqual(len(self.app.radio), 0)
        state = self.app.session_state
        self.assertNotIn("auth_client", state)
        self.assertNotIn("current", state)
        self.login(email="b@example.com")
        self.assertNotIn("game_cfg", self.app.session_state)

    def test_signup_validation_and_password_cleanup(self):
        self.assertEqual([tab.label for tab in self.app.tabs], ["Bejelentkezés", "Regisztráció"])
        for kwargs, message in (({"name": "   "}, "nevedet"),
                                ({"email": ""}, "e-mail-címedet"),
                                ({"password": "1234567", "confirmation": "1234567"}, "8 karakter"),
                                ({"confirmation": "different-password"}, "nem egyezik")):
            with self.subTest(kwargs=list(kwargs)):
                self.signup(**kwargs)
                self.assertTrue(any(message in e.value for e in self.app.error))
                self.assertEqual(len(self.backend.clients), 0)
                self.assertNotIn("auth_session", self.app.session_state)
                for key in ("signup_password", "signup_confirmation"):
                    self.assertFalse(self.app.text_input(key=key).value)
        self.signup(password="12345678", confirmation="12345678")
        self.assertIn("auth_session", self.app.session_state)

    def test_signup_auto_login_name_and_separate_empty_progress(self):
        self.login()
        self.nav(6)
        self.app.checkbox(key="check_1").check().run()
        button(self.app, "Kijelentkezés").click().run()
        self.signup(name="  Új Tanuló  ")
        self.assertTrue(any(t.value == "Új Tanuló" for t in self.app.text))
        self.assertTrue(any("uj@example.com" in c.value for c in self.app.caption))
        uid, metadata = self.backend.accounts["uj@example.com"]
        self.assertEqual(metadata, {"display_name": "Új Tanuló"})
        self.assertNotEqual(uid, USER_A)
        self.assertNotIn("signup_password", self.app.session_state)
        self.assertNotIn("signup_confirmation", self.app.session_state)
        self.nav(6)
        self.assertFalse(self.app.checkbox(key="check_1").value)
        self.app.checkbox(key="check_2").check().run()
        self.assertEqual({r["user_id"] for r in self.backend.rows["essays"]}, {USER_A, uid})
        button(self.app, "Kijelentkezés").click().run()
        self.assertNotIn("auth_client", self.app.session_state)
        self.login(email="uj@example.com")
        self.nav(6)
        self.assertTrue(self.app.checkbox(key="check_2").value)
        self.assertFalse(self.app.checkbox(key="check_1").value)
        button(self.app, "Kijelentkezés").click().run()
        self.login()
        self.nav(6)
        self.assertTrue(self.app.checkbox(key="check_1").value)
        self.assertFalse(self.app.checkbox(key="check_2").value)

    def test_signup_errors_and_no_session_do_not_unlock_content(self):
        for error, text in ((AuthApiError("Already registered", 422, "user_already_exists"), "már létezik"),
                            (AuthApiError("Weak", 422, "weak_password"), "erősebb"),
                            (AuthWeakPasswordError("Weak", 422, ["length"]), "erősebb"),
                            (AuthApiError("Invalid email", 422, "email_address_invalid"), "e-mail-címet"),
                            (AuthApiError("Disabled", 403, "signup_disabled"), "nem engedélyezett"),
                            (AuthApiError("Rate limit", 429, "over_request_rate_limit"), "Túl sok"),
                            (OSError("sensitive-provider-error"), "nem érhető el")):
            with self.subTest(error=type(error).__name__, message=text):
                self.backend.signup_error = error
                self.signup()
                self.assertTrue(any(text in e.value for e in self.app.error))
                self.assertFalse(any("sensitive-provider-error" in e.value for e in self.app.error))
                self.assertNotIn("auth_session", self.app.session_state)
                self.assertEqual(len(self.app.radio), 0)
                self.assertFalse(self.app.text_input(key="signup_password").value)
                self.assertFalse(self.app.text_input(key="signup_confirmation").value)
        self.backend.signup_error = None
        self.backend.signup_session = False
        self.signup()
        self.assertTrue(self.app.info)
        self.assertFalse(self.app.error)
        self.assertNotIn("auth_session", self.app.session_state)
        self.assertEqual(len(self.app.radio), 0)
        self.login(email="uj@example.com")
        self.assertTrue(self.app.radio)

    def test_display_name_cannot_control_user_id_or_render_html(self):
        self.signup(name="<b>" + USER_A + "</b>")
        uid, _ = self.backend.accounts["uj@example.com"]
        self.assertTrue(any(t.value == "<b>" + USER_A + "</b>" for t in self.app.text))
        self.nav(6)
        self.app.checkbox(key="check_1").check().run()
        self.assertEqual(self.backend.rows["essays"][0]["user_id"], uid)
        self.assertNotEqual(uid, USER_A)

    def test_all_pages_and_checkbox_reload(self):
        self.login()
        for index in range(9):
            self.nav(index)
        self.nav(6)
        self.app.checkbox(key="check_1").check().run()
        self.assert_clean()
        self.assertTrue(self.backend.rows["essays"][0]["learned"])
        self.nav(4)
        self.assertTrue(self.app.checkbox(key="essaybank_1").value)
        self.app.checkbox(key="essaybank_1").uncheck().run()
        self.nav(6)
        self.assertFalse(self.app.checkbox(key="check_1").value)
        self.app.checkbox(key="check_1").check().run()
        self.nav(1)
        self.app.checkbox(key="chapter_1").check().run()
        fresh = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
        self.login(app=fresh)
        self.nav(6, app=fresh)
        self.assertTrue(fresh.checkbox(key="check_1").value)
        self.nav(1, app=fresh)
        self.assertTrue(fresh.checkbox(key="chapter_1").value)

    def test_foundations_full_material_and_filters(self):
        self.login()
        button(self.app, "📖 Alapfogalmak, áttekintés – kezdd az alapokkal").click().run()
        self.assert_clean()
        self.assertEqual(self.app.session_state["nav"], "📖 Alapfogalmak, áttekintés")
        material = json.loads((ROOT / "data/foundations.json").read_text(encoding="utf-8"))
        self.assertEqual([h.value for h in self.app.header], [s["title"] for s in material["sections"]])
        images = self.app.get("image") or self.app.get("imgs")
        self.assertEqual(len(images), 41)
        self.assertEqual(len(self.app.table), 7)
        self.assertEqual(len(self.app.expander), 0)
        blocks = [b for s in material["sections"] for b in s["blocks"]]
        for block in blocks:
            if "path" in block:
                self.assertTrue((ROOT / "data" / block["path"]).is_file())
        self.assertTrue((ROOT / "data" / material["source_pdf"]).read_bytes().startswith(b"%PDF-"))
        self.assertEqual({p for s in material["sections"] for p in s["source_pages"]}, set(range(1, 16)))
        key = next(c.key for c in self.app.checkbox if c.key and c.key.startswith("foundations_solution_"))
        self.app.checkbox(key=key).check().run()
        self.assert_clean()
        self.assertTrue(any("Helyes válasz: Veleszületett" in e.value for e in self.app.success))
        self.app.selectbox(key="foundations_topic").select(7).run()
        self.assert_clean()
        self.assertEqual([h.value for h in self.app.header], [material["sections"][7]["title"]])
        self.app.text_input(key="foundations_query").input("nincsilyenfogalom").run()
        self.assert_clean()
        self.assertEqual(len(self.app.header), 0)
        self.assertTrue(any("Nincs találat" in e.value for e in self.app.info))
        self.app.selectbox(key="foundations_topic").select(-1)
        self.app.text_input(key="foundations_query").input("komplementrendszer").run()
        self.assert_clean()
        self.assertTrue(any("komplementrendszer" in h.value.lower() for h in self.app.header))
        self.assertEqual(self.backend.rows, {"attempts": [], "essays": [], "chapters": []})

    def test_answers_and_user_isolation(self):
        self.login()
        self.game()
        self.answer(False)
        button(self.app, "Következő kérdés →").click().run()
        self.answer(True)
        self.assertEqual([r["success"] for r in self.backend.rows["attempts"]], [False, True])
        self.nav(7)
        self.assertTrue(self.app.dataframe)
        button(self.app, "Kijelentkezés").click().run()
        self.login(email="b@example.com")
        self.nav(7)
        self.assertEqual(len(self.app.dataframe), 0)
        self.assertEqual(len(self.backend.rows["attempts"]), 2)
        self.assertIsNot(self.backend.clients[0], self.backend.clients[1])

    def test_card_flash_and_wrong_question_filters(self):
        self.login()
        self.game()
        self.answer(False)
        wrong_id = self.app.session_state["current"]
        self.app.selectbox(key="game_scope").select("Csak jelenleg elrontott").run()
        button(self.app, "Új kör indítása (1 kérdés)").click().run()
        self.assertEqual(self.app.session_state["current"], wrong_id)
        self.answer(True)
        self.app.run()
        self.assertIn("Új kör indítása (0 kérdés)", [b.label for b in self.app.button])
        self.app.selectbox(key="game_scope").select("Minden korábban elrontott").run()
        self.assertIn("Új kör indítása (1 kérdés)", [b.label for b in self.app.button])
        self.app.radio(key="game_mode").set_value("Kártyák • tudtam / nem tudtam").run()
        button(self.app, "Új kör indítása (1 kérdés)").click().run()
        button(self.app, "Megfordítom a kártyát").click().run()
        button(self.app, "Tudtam / jó →").click().run()
        self.assert_clean()
        self.app.radio(key="game_mode").set_value("Villámkvíz • igaz / hamis").run()
        button(self.app, "Új kör indítása (1 kérdés)").click().run()
        correct = QUESTIONS[self.app.session_state["current"]]["correct"]
        button(self.app, "Igaz" if self.app.session_state["candidate"] == correct else "Hamis").click().run()
        self.assert_clean()
        self.assertEqual(len(self.backend.rows["attempts"]), 4)
        self.assertEqual(len({r["mode"] for r in self.backend.rows["attempts"]}), 3)

    def test_save_response_lost_retry_is_idempotent(self):
        self.login()
        self.game()
        self.backend.fail_after_commit = True
        self.answer(True)
        self.assertTrue(self.app.error)
        self.assertIsNone(self.app.session_state["feedback"])
        self.assertEqual(self.app.session_state["round_done"], 0)
        self.assertEqual(len(self.backend.rows["attempts"]), 1)
        button(self.app, "Kapcsolat és mentés újrapróbálása").click().run()
        button(self.app, "Válasz mentésének újrapróbálása").click().run()
        self.assert_clean()
        self.assertEqual(len(self.backend.rows["attempts"]), 1)
        self.assertEqual(self.app.session_state["round_done"], 1)
        self.assertTrue(self.app.session_state["feedback"])

    def test_checkbox_failure_keeps_pending_change(self):
        self.login()
        self.nav(6)
        self.backend.fail_write = True
        self.app.checkbox(key="check_1").check().run()
        self.assertTrue(self.app.error)
        self.assertEqual(self.backend.rows["essays"], [])
        button(self.app, "Kapcsolat és mentés újrapróbálása").click().run()
        self.assert_clean()
        self.assertTrue(self.app.checkbox(key="check_1").value)
        self.assertTrue(self.backend.rows["essays"][0]["learned"])

    def test_expired_token_refresh_and_rejected_refresh(self):
        self.login()
        client = self.app.session_state["auth_client"]
        client.session.expires_at = 0
        self.app.run()
        self.assert_clean()
        self.assertEqual(client.refreshes, 1)
        client.session.expires_at = 0
        client.refresh_error = AuthApiError("Invalid refresh", 400, "refresh_token_not_found")
        self.app.run()
        self.assert_clean()
        self.assertEqual(len(self.app.radio), 0)
        self.assertTrue(self.app.error)

    def test_reset_preserves_login(self):
        self.login()
        self.game()
        self.answer(True)
        self.nav(7)
        next(c for c in self.app.checkbox if c.label == "Biztosan törlöm az összes haladásomat").check().run()
        button(self.app, "Haladás törlése").click().run()
        self.assert_clean()
        self.assertIn("auth_client", self.app.session_state)
        self.assertEqual(self.backend.rows["attempts"], [])

    def test_transient_refresh_failure_preserves_session_and_blocks_content(self):
        self.login()
        client = self.app.session_state["auth_client"]
        client.session.expires_at = 0
        client.refresh_error = OSError("offline")
        self.app.run()
        self.assert_clean()
        self.assertTrue(self.app.error)
        self.assertEqual(len(self.app.radio), 0)
        self.assertIn("auth_client", self.app.session_state)
        client.refresh_error = None
        self.app.run()
        self.assert_clean()
        self.assertTrue(self.app.radio)


if __name__ == "__main__":
    unittest.main()
