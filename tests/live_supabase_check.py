"""Kézi integrációs/RLS teszt: két külön, üres TESZTFIÓK és valódi Supabase szükséges.

Futtatás a projekt gyökeréből: python -m tests.live_supabase_check
Nem része az offline unittest discover futtatásnak. Jelszó csak getpass-szal.
"""
import getpass
import tomllib
from pathlib import Path
from uuid import uuid4

from postgrest.exceptions import APIError

from auth import new_client, validate_config
from database import Database


def must_deny(operation):
    try:
        result = operation()
    except APIError as exc:
        # A kapcsolat/séma hibáját nem tekintjük sikeres RLS-ellenőrzésnek.
        if str(exc.code) not in ("42501", "PGRST301", "PGRST302"):
            raise AssertionError("Nem jogosultsági hiba érkezett.") from None
        return
    raise AssertionError(f"A kérésnek tiltva kellett volna lennie, eredmény: {type(result).__name__}")


def main():
    config = tomllib.loads(Path(".streamlit/secrets.toml").read_text(encoding="utf-8"))
    url, key = config["SUPABASE_URL"], config["SUPABASE_KEY"]
    validate_config(url, key)
    clients, owned = [], []
    try:
        for name in ("A", "B"):
            client = new_client(url, key)
            clients.append(client)
            email = input(f"{name} TESZTFIÓK e-mail: ").strip()
            password = getpass.getpass(f"{name} jelszó: ")
            try:
                result = client.auth.sign_in_with_password({"email": email, "password": password})
            finally:
                password = None
            if not result.user or not result.session:
                raise AssertionError("Sikertelen belépés.")
            uid = str(result.user.id)
            for table in ("attempts", "essays", "chapters", "migration_imports"):
                if client.table(table).select("user_id").eq("user_id", uid).limit(1).execute().data:
                    raise AssertionError("Csak teljesen üres tesztfiókok használhatók.")
            owned.append((client, uid))
        (a, aid), (b, bid) = owned
        assert aid != bid, "Két különböző felhasználó szükséges."
        da, db = Database(a, aid), Database(b, bid)
        first, second = str(uuid4()), str(uuid4())
        da.record(100, False, "RLS integrációs teszt", "Hamis", first)
        da.record(100, True, "RLS integrációs teszt", "Igaz", second)
        da.record(100, True, "RLS integrációs teszt", "Igaz", second)
        da.mark("essays", 20, True)
        da.mark("chapters", 12, True)
        da.init()
        assert da.stats()[100]["attempts"] == 2
        assert da.stats()[100]["wrong_count"] == 1 and da.stats()[100]["mastered"]
        assert 20 in da.learned("essays") and 12 in da.learned("chapters")
        db.init()
        assert not db.stats() and not db.learned("essays")

        for table in ("attempts", "question_progress", "essays", "chapters", "migration_imports"):
            assert b.table(table).select("*").eq("user_id", aid).execute().data == []
        must_deny(lambda: b.table("attempts").insert({
            "user_id": aid, "qid": 1, "mode": "tiltott", "success": True}).execute())
        must_deny(lambda: b.table("essays").insert({"user_id": aid, "eid": 1, "learned": True}).execute())
        assert b.table("essays").update({"learned": False}).eq("user_id", aid).eq("eid", 20).execute().data == []
        assert b.table("essays").delete().eq("user_id", aid).eq("eid", 20).execute().data == []
        # USING teljesül, WITH CHECK sérül: saját sor tulajdonosának átírása is tiltott.
        must_deny(lambda: a.table("essays").update({"user_id": bid}).eq("user_id", aid).eq("eid", 20).execute())
        da.init()
        assert 20 in da.learned("essays")
        anonymous = new_client(url, key)
        for table in ("attempts", "question_progress", "essays", "chapters", "migration_imports"):
            must_deny(lambda table=table: anonymous.table(table).select("*").execute())

        # Mindkét fiókban legyen adat, hogy a saját törlés elkülönítését is teszteljük.
        db.mark("essays", 1, True)
        da.reset()
        da.init()
        db.init()
        assert not da.stats() and not da.learned("essays") and not da.learned("chapters")
        assert 1 in db.learned("essays")
        print("SIKER: valódi mentés, visszatöltés, idempotens ismétlés, két fiók, RLS és saját törlés.")
    finally:
        # Kizárólag a fenti teszt által használt, előzetesen üres fiókok adatai.
        for client, uid in owned:
            for table in ("attempts", "essays", "chapters", "migration_imports"):
                client.table(table).delete().eq("user_id", uid).execute()
        for client in clients:
            try:
                client.auth.sign_out(options={"scope": "local"})
            except Exception:
                pass


if __name__ == "__main__":
    main()
