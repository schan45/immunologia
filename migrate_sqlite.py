"""Kézi SQLite-import saját, hitelesített, üres Supabase-fiókba. Nem az app része."""
import argparse
import getpass
import hashlib
import json
import sqlite3
import tomllib
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from auth import new_client, validate_config


def timestamp(value):
    if not value:
        raise ValueError("Hiányzó időpont a régi adatbázisban.")
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        # A régi storage.py SQLite CURRENT_TIMESTAMP-ja UTC-t használt.
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc).isoformat()


def read_legacy(path):
    path = Path(path).resolve(strict=True)
    # mode=ro: a migráció nem hoz létre és nem ír át SQLite-fájlt.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN")
        if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Az SQLite-fájl sérült; az import nem indult el.")
        attempts = [dict(r) for r in conn.execute("SELECT * FROM attempts ORDER BY id")]
        progress = [dict(r) for r in conn.execute("SELECT * FROM question_progress")]
        essays = [dict(r) for r in conn.execute("SELECT * FROM essays ORDER BY eid")]
        chapters = [dict(r) for r in conn.execute("SELECT * FROM chapters ORDER BY cid")]
    computed = {}
    for row in attempts:
        if row["success"] not in (0, 1) or not 1 <= row["qid"] <= 100:
            raise ValueError("Érvénytelen kérdésazonosító vagy eredmény a régi adatbázisban.")
        row["created_at"] = timestamp(row["created_at"])
    attempts.sort(key=lambda r: (r["created_at"], r["id"]))
    for row in attempts:
        values = computed.setdefault(row["qid"], dict(attempts=0, correct_count=0, wrong_count=0))
        values["attempts"] += 1
        values["correct_count"] += row["success"]
        values["wrong_count"] += 1 - row["success"]
        values["mastered"] = row["success"]
        values["last_at"] = row["created_at"]
    actual = {r["qid"]: {k: timestamp(v) if k == "last_at" else v
                           for k, v in r.items() if k != "qid"} for r in progress}
    if computed != actual:
        raise ValueError("A régi válasznapló és kérdésösszesítés eltér. Az import leállt, adatot nem hagy ki.")
    for rows, key, upper in ((essays, "eid", 20), (chapters, "cid", 12)):
        for row in rows:
            if not 1 <= row[key] <= upper or row["learned"] not in (0, 1):
                raise ValueError("Érvénytelen tananyagazonosító vagy jelölés a régi adatbázisban.")
            row["learned"] = bool(row["learned"])
    payload = {
        "attempts": [{k: bool(r[k]) if k == "success" else r[k]
                      for k in ("qid", "mode", "success", "answer", "created_at")} for r in attempts],
        "essays": [{"eid": r["eid"], "learned": r["learned"], "updated_at": timestamp(r["updated_at"])}
                   for r in essays],
        "chapters": chapters,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return payload, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite", type=Path, required=True, help="A meglévő SQLite-fájl elérési útja")
    parser.add_argument("--email", help="A célfiók e-mail-címe")
    parser.add_argument("--user-id", help="A célfiók UUID-ja az Authentication / Users oldalról")
    parser.add_argument("--secrets", type=Path, default=Path(".streamlit/secrets.toml"))
    parser.add_argument("--dry-run", action="store_true", help="Csak helyi, olvasási ellenőrzés")
    args = parser.parse_args()
    client = None
    try:
        payload, digest = read_legacy(args.sqlite)
        print(f"Ellenőrizve: {len(payload['attempts'])} válasz, {len(payload['essays'])} esszéjelölés, "
              f"{len(payload['chapters'])} fejezetjelölés.")
        if args.dry_run:
            print("Helyi ellenőrzés kész. Supabase-kapcsolat és módosítás nem történt.")
            return 0
        if not args.email or not args.user_id:
            raise ValueError("Importhoz a --email és --user-id paraméter is kötelező.")
        expected = str(UUID(args.user_id))
        config = tomllib.loads(args.secrets.read_text(encoding="utf-8"))
        validate_config(config["SUPABASE_URL"], config["SUPABASE_KEY"])
        client = new_client(config["SUPABASE_URL"], config["SUPABASE_KEY"])
        password = getpass.getpass("Supabase-jelszó (nem jelenik meg): ")
        try:
            result = client.auth.sign_in_with_password({"email": args.email, "password": password})
        finally:
            password = None
        if not result.user or not result.session or str(result.user.id) != expected:
            raise ValueError("A hitelesített fiók UUID-ja nem egyezik a megadott célfiókkal. Import nem történt.")
        print(f"Célfiók: {result.user.email} / {expected}")
        if input(f"Jóváhagyáshoz írd be: IMPORT {expected}\n").strip() != f"IMPORT {expected}":
            print("Import megszakítva.")
            return 1
        # A függvény saját auth.uid()-hoz importál; user_id nem kerülhet a payloadba.
        result = client.rpc("import_legacy_progress", {"payload": payload, "source_hash": digest}).execute()
        if result.data is True:
            print("Az import sikerült. Az SQLite-fájl változatlan.")
        elif result.data is False:
            print("Ezt a mentést már importáltad. Nem keletkeztek ismétlődő adatok.")
        else:
            raise ValueError("Az import nem kapott sikeres visszaigazolást.")
        return 0
    except (ValueError, FileNotFoundError) as exc:
        print(str(exc))
        return 1
    except Exception:
        print("Az import nem sikerült. Ellenőrizd a belépést, a sémát, a kapcsolatot és azt, hogy üres-e a célfiók. "
              "Hálózati hiba után ugyanaz az import biztonságosan újraindítható.")
        return 1
    finally:
        if client is not None:
            try:
                client.auth.sign_out(options={"scope": "local"})
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
