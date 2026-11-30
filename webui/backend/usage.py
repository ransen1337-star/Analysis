"""Persistent, bounded API request history and aggregates."""
from __future__ import annotations
import sqlite3
import time
from contextlib import contextmanager, closing
from main.config import LOCAL_STATE_DIR

@contextmanager
def database():
    LOCAL_STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(LOCAL_STATE_DIR / 'usage.sqlite3', timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('''CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY, at REAL NOT NULL, key_id TEXT, key_name TEXT,
            platform TEXT, method TEXT, path TEXT, ip TEXT, status INTEGER, duration_ms REAL)''')
        db.execute('CREATE INDEX IF NOT EXISTS requests_at ON requests(at)')
        with db:
            yield db


def record(values: dict):
    with database() as db:
        db.execute('''INSERT INTO requests (at,key_id,key_name,platform,method,path,ip,status,duration_ms)
            VALUES (:at,:key_id,:key_name,:platform,:method,:path,:ip,:status,:duration_ms)''', values)
        # Retain at most 100,000 requests and thirty days of history.
        db.execute('DELETE FROM requests WHERE id <= (SELECT MAX(id)-100000 FROM requests) OR at < ?', (time.time()-30*86400,))


def query(*, start: float, end: float, platform: str = '', key_id: str = '', status: str = '', ip: str = '', path: str = '', page: int = 1, page_size: int = 20):
    clauses, args = ['at >= ?', 'at <= ?'], [start, end]
    for field, value in [('platform', platform), ('key_id', key_id), ('ip', ip)]:
        if value:
            clauses.append(f'{field} = ?')
            args.append(value)
    if path:
        clauses.append('instr(path, ?) > 0')
        args.append(path)
    if status in {'success','error','limited'}:
        clauses.append({'success':'status < 400', 'error':'status >= 400', 'limited':'status = 429'}[status])
    where = ' WHERE ' + ' AND '.join(clauses)
    with database() as db:
        summary = dict(db.execute('''SELECT COUNT(*) AS total, COALESCE(SUM(status < 400),0) AS success,
            COALESCE(SUM(status >= 400),0) AS errors, COALESCE(SUM(status = 429),0) AS limited,
            COALESCE(AVG(duration_ms),0) AS average_ms FROM requests''' + where, args).fetchone())
        rows = [dict(row) for row in db.execute('SELECT * FROM requests'+where+' ORDER BY at DESC, id DESC LIMIT ? OFFSET ?', [*args,page_size,(page-1)*page_size])]
        # Epoch buckets keep aggregation independent of the server timezone.
        bucket = 3600 if end-start <= 2*86400 else 86400
        trend = [dict(row) for row in db.execute(f'''SELECT CAST(at / {bucket} AS INTEGER)*{bucket} AS at,
            COUNT(*) AS total, SUM(status >= 400) AS errors, AVG(duration_ms) AS average_ms
            FROM requests''' + where + ' GROUP BY 1 ORDER BY 1',args)]
        platforms = [dict(row) for row in db.execute('SELECT platform, COUNT(*) AS total FROM requests'+where+' GROUP BY platform ORDER BY total DESC',args)]
        key_options = [dict(row) for row in db.execute("SELECT key_id AS id, MAX(key_name) AS name FROM requests GROUP BY key_id ORDER BY name")]
    return {'summary':summary,'rows':rows,'trend':trend,'platforms':platforms,'keys':key_options,'page':page,'page_size':page_size,'bucket_seconds':bucket}
