"""Sessionönként elkülönített Supabase Authentication, tartós böngészős tároló nélkül."""
import base64
import json
import time
from urllib.parse import urlparse

import streamlit as st
from supabase import Client, ClientOptions, create_client
from supabase_auth.errors import AuthApiError, AuthWeakPasswordError


class ConfigurationError(Exception):
    pass


def read_config():
    try:
        url = str(st.secrets["SUPABASE_URL"]).strip()
        key = str(st.secrets["SUPABASE_KEY"]).strip()
    except (KeyError, FileNotFoundError):
        raise ConfigurationError(
            "Hiányzik a Supabase beállítása. Add meg a SUPABASE_URL és SUPABASE_KEY "
            "értékét a Streamlit secrets beállításaiban."
        ) from None
    validate_config(url, key)
    return url, key


def validate_config(url, key):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ConfigurationError("A SUPABASE_URL teljes, https:// kezdetű projektcím legyen.")
    # Ez konfigurációellenőrzés, nem JWT-hitelesítés; a tokent a Supabase ellenőrzi.
    if not key.startswith("sb_publishable_"):
        try:
            payload = key.split(".")[1]
            role = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["role"]
        except (ValueError, KeyError, IndexError, UnicodeDecodeError):
            role = None
        if role != "anon":
            raise ConfigurationError(
                "A SUPABASE_KEY publishable vagy legacy anon kulcs legyen. "
                "Secret és service_role kulcs nem használható."
            )


def new_client(url, key) -> Client:
    # Nincs cache és háttérben futó tokenfrissítő: minden böngészős session saját kliens.
    return create_client(url, key, options=ClientOptions(
        auto_refresh_token=False, persist_session=True, postgrest_client_timeout=15
    ))


def clear_session():
    # A játék, checkboxok, visszajelzések és a hitelesítés is eltűnik.
    st.session_state.clear()


def _start_session(client, session):
    clear_session()
    st.session_state["auth_client"] = client
    st.session_state["auth_session"] = session


def logout():
    client = st.session_state.get("auth_client")
    try:
        if client is not None:
            client.auth.sign_out(options={"scope": "local"})
    except Exception:
        # A helyi kijelentkezés hálózati hiba esetén is megtörténik.
        pass
    finally:
        clear_session()
    st.rerun()


def _submit_login():
    email = st.session_state.get("login_email", "").strip()
    password = st.session_state.pop("login_password", "")
    if not email or not password:
        st.session_state["login_error"] = "Add meg az e-mail-címedet és a jelszavadat."
        return
    try:
        client = new_client(*read_config())
        result = client.auth.sign_in_with_password({"email": email, "password": password})
        if result.session is None or result.user is None:
            raise ValueError("Missing session")
    except ConfigurationError as exc:
        st.session_state["login_error"] = str(exc)
    except AuthApiError:
        st.session_state["login_error"] = (
            "Sikertelen bejelentkezés. Ellenőrizd az e-mail-címet és a jelszót. "
            "Ha továbbra sem sikerül, keresd az alkalmazás kezelőjét."
        )
    except Exception:
        st.session_state["login_error"] = (
            "A bejelentkezési szolgáltatás most nem érhető el. Próbáld újra később."
        )
    else:
        _start_session(client, result.session)
    finally:
        # Jelszót nem őrzünk meg, és kivétel/szolgáltatói válasz nem kerül naplóba.
        password = None


def _signup_error(exc):
    code = getattr(exc, "code", None)
    if code in ("user_already_exists", "email_exists"):
        return "Ezzel az e-mail-címmel már létezik fiók. Jelentkezz be a Bejelentkezés fülön."
    if code == "weak_password":
        return ("A jelszó nem felel meg a biztonsági követelményeknek. "
                "Adj meg legalább 8 karakteres, erősebb jelszót.")
    if code in ("email_address_invalid", "validation_failed"):
        return "Ellenőrizd az e-mail-címet és a megadott adatokat."
    if code in ("signup_disabled", "email_provider_disabled"):
        return "A regisztráció jelenleg nem engedélyezett. Keresd az alkalmazás kezelőjét."
    if code in ("over_request_rate_limit", "over_email_send_rate_limit") or exc.status == 429:
        return "Túl sok regisztrációs próbálkozás történt. Várj egy kicsit, majd próbáld újra."
    return "A regisztráció nem sikerült. Ellenőrizd az adatokat, vagy próbáld újra később."


def _submit_signup():
    name = st.session_state.get("signup_name", "").strip()
    email = st.session_state.get("signup_email", "").strip()
    # Mindkét jelszómező már a helyi ellenőrzés előtt kiürül, hiba esetén is.
    password = st.session_state.pop("signup_password", "")
    confirmation = st.session_state.pop("signup_confirmation", "")
    st.session_state.pop("signup_error", None)
    st.session_state.pop("signup_notice", None)
    try:
        if not name or not email:
            st.session_state["signup_error"] = "Add meg a megjelenítendő nevedet és az e-mail-címedet."
            return
        if len(password) < 8:
            st.session_state["signup_error"] = "A jelszó legyen legalább 8 karakter hosszú."
            return
        if password != confirmation:
            st.session_state["signup_error"] = "A két megadott jelszó nem egyezik."
            return
        client = new_client(*read_config())
        result = client.auth.sign_up({
            "email": email,
            "password": password,
            "options": {"data": {"display_name": name}},
        })
        if result.user is None:
            st.session_state["signup_error"] = "A regisztráció nem kapott sikeres visszaigazolást. Próbáld újra később."
        elif result.session is not None:
            _start_session(client, result.session)
        else:
            # Munkamenet nélküli válasz nem jogosít fel a tananyag elérésére.
            st.session_state["signup_notice"] = (
                "A regisztráció után nem érkezett bejelentkezési munkamenet. "
                "Próbálj bejelentkezni a Bejelentkezés fülön. Ha nem sikerül, "
                "az alkalmazás kezelője ellenőrizze a Supabase beállításait."
            )
    except ConfigurationError as exc:
        st.session_state["signup_error"] = str(exc)
    except (AuthApiError, AuthWeakPasswordError) as exc:
        st.session_state["signup_error"] = _signup_error(exc)
    except Exception:
        st.session_state["signup_error"] = "A regisztrációs szolgáltatás most nem érhető el. Próbáld újra később."
    finally:
        # Nem tároljuk és nem naplózzuk a jelszót, a megerősítést vagy az API-választ.
        password = confirmation = None


def require_login():
    """A tananyag betöltése előtt hívandó; visszaadja a saját klienst és usert."""
    session = st.session_state.get("auth_session")
    client = st.session_state.get("auth_client")
    if session is not None and client is not None:
        if not session.expires_at or session.expires_at <= time.time() + 60:
            try:
                result = client.auth.refresh_session(session.refresh_token)
                if result.session is None:
                    raise ValueError("Missing session")
                session = result.session
                st.session_state["auth_session"] = session
            except AuthApiError as exc:
                if int(exc.status or 0) in (400, 401, 403, 422):
                    clear_session()
                    st.session_state["login_error"] = "A munkamenet lejárt. Jelentkezz be újra."
                    st.rerun()
                st.error("A munkamenet frissítése nem sikerült. Próbáld újra később.")
                if st.button("Kijelentkezés", key="refresh_logout"):
                    logout()
                st.stop()
            except Exception:
                st.error("A munkamenet frissítéséhez nem érhető el a Supabase. Próbáld újra.")
                if st.button("Kijelentkezés", key="refresh_logout"):
                    logout()
                st.stop()
        with st.sidebar:
            metadata = getattr(session.user, "user_metadata", None) or {}
            name = metadata.get("display_name")
            # Csak szöveges megjelenítés; jogosultsághoz továbbra is user.id kell.
            st.text(name.strip() if isinstance(name, str) and name.strip() else "Tanuló")
            st.caption(f"Bejelentkezve: {session.user.email}")
            if st.button("Kijelentkezés", use_container_width=True):
                logout()
        return client, session.user

    try:
        read_config()
    except ConfigurationError as exc:
        st.error(str(exc))
        st.stop()
    st.markdown('<div class="hero"><div class="eyebrow">IMMUNO • 2026</div>'
                '<h1>Üdvözöl az Immuno!</h1><p>Jelentkezz be, vagy hozz létre saját fiókot a tanuláshoz.</p></div>',
                unsafe_allow_html=True)
    login_tab, signup_tab = st.tabs(["Bejelentkezés", "Regisztráció"])
    with login_tab:
        with st.form("login_form"):
            st.text_input("E-mail-cím", key="login_email")
            st.text_input("Jelszó", type="password", key="login_password")
            st.form_submit_button("Bejelentkezés", type="primary", on_click=_submit_login)
        if st.session_state.get("login_error"):
            st.error(st.session_state["login_error"])
    with signup_tab:
        with st.form("signup_form"):
            st.text_input("Megjelenítendő név", key="signup_name", max_chars=100)
            st.text_input("E-mail-cím", key="signup_email")
            st.text_input("Jelszó", type="password", key="signup_password", help="Legalább 8 karakter.")
            st.text_input("Jelszó megerősítése", type="password", key="signup_confirmation")
            st.form_submit_button("Regisztráció", type="primary", on_click=_submit_signup)
        if st.session_state.get("signup_error"):
            st.error(st.session_state["signup_error"])
        if st.session_state.get("signup_notice"):
            st.info(st.session_state["signup_notice"])
        st.caption("Saját fiókoddal üres tanulási haladásról indulsz. A mentés a fiókodhoz tartozik.")
    st.stop()
