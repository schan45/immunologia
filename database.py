"""Supabase-mentés a meglévő storage API-jához igazodva. Nincs globális kliens."""
import csv
import io
from uuid import uuid4

from postgrest.exceptions import APIError


class DatabaseError(Exception):
    """Felhasználónak is megjeleníthető, érzékeny részleteket nem tartalmazó hiba."""


class Database:
    def __init__(self, client, user_id):
        self.client = client
        self.user_id = str(user_id)
        self._stats = {}
        self._learned = {}
        self._history = []

    def _execute(self, query):
        try:
            return query.execute().data
        except APIError as exc:
            if str(exc.code) in ("PGRST301", "PGRST303", "42501"):
                message = "A mentéshez nincs érvényes jogosultság. Jelentkezz ki, majd be újra."
            else:
                message = "A felhőadatbázis művelete nem sikerült. Ellenőrizd a kapcsolatot és az adatbázis beállításait."
            raise DatabaseError(message) from None
        except Exception:
            raise DatabaseError("A felhőadatbázis nem érhető el. Próbáld újra később.") from None

    def _rows(self, table, columns, order):
        # A PostgREST alapértelmezett sorlimitje miatt az előzményeket lapozzuk.
        rows = []
        offset = 0
        while True:
            page = self._execute(self.client.table(table).select(columns)
                                 .eq("user_id", self.user_id).order(order)
                                 .range(offset, offset + 499))
            rows.extend(page)
            if len(page) < 500:
                return rows
            offset += 500

    def init(self):
        # Csak az aktuális Streamlit-futtatás idejére tárolunk olvasási pillanatképet.
        # Minden interakció/újranyitás újra lekérdezi a felhőben lévő haladást.
        progress = self._rows("question_progress", "*", "qid")
        self._stats = {r["qid"]: r for r in progress}
        for kind, key in (("essays", "eid"), ("chapters", "cid")):
            rows = self._rows(kind, f"{key},learned", key)
            self._learned[kind] = {r[key] for r in rows if r["learned"]}
        self._history = self._rows("attempts", "id,qid,mode,success,answer,created_at,sequence", "sequence")
        self._history.sort(key=lambda r: (r["created_at"], r["sequence"]), reverse=True)

    def stats(self):
        return self._stats

    def learned(self, kind):
        if kind not in ("essays", "chapters"):
            raise ValueError(kind)
        return self._learned[kind]

    def record(self, qid, success, mode, answer="", attempt_id=None):
        # Ugyanazon válasz hálózati hiba utáni újraküldése sem számít új próbálkozásnak.
        data = {"id": str(attempt_id or uuid4()), "user_id": self.user_id,
                "qid": qid, "success": bool(success), "mode": mode, "answer": str(answer)}
        result = self._execute(self.client.table("attempts").upsert(
            data, on_conflict="user_id,id", ignore_duplicates=True))
        if not result:
            # Bizonytalan kimenetelű korábbi kérés után ténylegesen ellenőrizzük a mentést.
            saved = self._execute(self.client.table("attempts").select("id,qid,success,mode,answer")
                                  .eq("user_id", self.user_id).eq("id", data["id"]))
            expected = {k: data[k] for k in ("id", "qid", "success", "mode", "answer")}
            if saved != [expected]:
                raise DatabaseError("A válasz mentése nem igazolható. Próbáld újra ugyanazt a választ.")

    def mark(self, kind, id_, value):
        if kind not in ("essays", "chapters"):
            raise ValueError(kind)
        key = "eid" if kind == "essays" else "cid"
        rows = self._execute(self.client.table(kind).upsert(
            {"user_id": self.user_id, key: id_, "learned": bool(value)},
            on_conflict=f"user_id,{key}"))
        if not rows:
            raise DatabaseError("A jelölés mentése nem igazolható. Próbáld újra.")
        learned = self._learned.setdefault(kind, set())
        if value:
            learned.add(id_)
        else:
            learned.discard(id_)

    def history(self):
        return [{k: r[k] for k in ("qid", "mode", "success", "answer", "created_at")}
                for r in self._history]

    def export_csv(self):
        out = io.StringIO()
        writer = csv.writer(out)
        fields = ("qid", "mode", "success", "answer", "created_at")
        writer.writerow(fields)
        for row in reversed(self.history()):
            writer.writerow([int(row[k]) if k == "success" else row[k] for k in fields])
        return out.getvalue().encode("utf-8-sig")

    def reset(self):
        self._execute(self.client.rpc("reset_my_progress", {}))
