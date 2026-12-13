"""Local persistence, independent of Streamlit. Stable question IDs from the source bank."""
import os, sqlite3, io, csv
from pathlib import Path
from contextlib import contextmanager
DB = Path(os.environ.get('IMMUNO_DB', str(Path(__file__).parent / 'progress.sqlite3')))
@contextmanager
def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn=sqlite3.connect(DB, timeout=15)
    conn.row_factory=sqlite3.Row
    try:
        conn.execute('PRAGMA foreign_keys=ON')
        yield conn
        conn.commit()
    finally: conn.close()
def init():
    with connect() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS question_progress(qid INTEGER PRIMARY KEY, attempts INTEGER NOT NULL DEFAULT 0, correct_count INTEGER NOT NULL DEFAULT 0, wrong_count INTEGER NOT NULL DEFAULT 0, mastered INTEGER NOT NULL DEFAULT 0, last_at TEXT);
        CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY AUTOINCREMENT, qid INTEGER NOT NULL, mode TEXT NOT NULL, success INTEGER NOT NULL CHECK(success IN (0,1)), answer TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS essays(eid INTEGER PRIMARY KEY, learned INTEGER NOT NULL CHECK(learned IN (0,1)), updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS chapters(cid INTEGER PRIMARY KEY, learned INTEGER NOT NULL CHECK(learned IN (0,1)));''')
def record(qid, success, mode, answer=''):
    success=int(bool(success))
    with connect() as c:
        c.execute('INSERT INTO attempts(qid,mode,success,answer) VALUES(?,?,?,?)',(qid,mode,success,str(answer)))
        c.execute('''INSERT INTO question_progress(qid,attempts,correct_count,wrong_count,mastered,last_at) VALUES(?,1,?,?,?,CURRENT_TIMESTAMP)
        ON CONFLICT(qid) DO UPDATE SET attempts=attempts+1, correct_count=correct_count+excluded.correct_count, wrong_count=wrong_count+excluded.wrong_count, mastered=excluded.mastered,last_at=CURRENT_TIMESTAMP''',(qid,success,1-success,success))
def stats():
    with connect() as c:return {r['qid']:dict(r) for r in c.execute('SELECT * FROM question_progress')}
def learned(kind):
    if kind not in ('essays','chapters'):raise ValueError(kind)
    key='eid' if kind=='essays' else 'cid'
    with connect() as c:return {r[0] for r in c.execute(f'SELECT {key} FROM {kind} WHERE learned=1')}
def mark(kind, id_, value):
    if kind not in ('essays','chapters'):raise ValueError(kind)
    key='eid' if kind=='essays' else 'cid'
    with connect() as c:c.execute(f'INSERT INTO {kind}({key},learned) VALUES(?,?) ON CONFLICT({key}) DO UPDATE SET learned=excluded.learned',(id_,int(value)))
def history():
    with connect() as c:return [dict(r) for r in c.execute('SELECT qid,mode,success,answer,created_at FROM attempts ORDER BY id DESC')]
def export_csv():
    out=io.StringIO(); w=csv.writer(out);w.writerow(['qid','mode','success','answer','created_at']);w.writerows([list(r.values()) for r in reversed(history())]);return out.getvalue().encode('utf-8-sig')
def reset():
    with connect() as c:
        for table in ('attempts','question_progress','essays','chapters'):c.execute(f'DELETE FROM {table}')
