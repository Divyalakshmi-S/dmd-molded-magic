"""Staged PostgreSQL adapter. Requires psycopg 3 and owner-supplied DATABASE_URL."""
from contextlib import contextmanager
import re
class Row(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)
def row_factory(cur):
    names = [d.name for d in cur.description] if cur.description else []
    return lambda values: Row(zip(names, values))
def translate(sql):
    sql = sql.replace('?', '%s')
    sql = sql.replace('INSERT OR REPLACE INTO limits VALUES(%s,%s,%s)',
                      'INSERT INTO limits VALUES(%s,%s,%s) ON CONFLICT(key) DO UPDATE SET count=excluded.count,expires=excluded.expires')
    sql = re.sub(r"strftime\('(%Y-%m(?:-%d)?)',o\.created,'unixepoch','\+330 minutes'\)",
                 lambda m: "to_char(to_timestamp(o.created) AT TIME ZONE 'Asia/Kolkata','" + ('YYYY-MM-DD' if m[1].endswith('%d') else 'YYYY-MM') + "')",sql)
    return sql
class Connection:
    def __init__(self, conn): self.conn=conn
    def execute(self, sql, args=()): return self.conn.execute(translate(sql),args)
@contextmanager
def connect(url, initialize=False):
    import psycopg
    with psycopg.connect(url, connect_timeout=10, row_factory=row_factory, prepare_threshold=None) as conn:
        with conn.transaction():
            conn.execute("SET LOCAL statement_timeout = '25000ms'")
            conn.execute("SET LOCAL lock_timeout = '15000ms'")
            conn.execute('SELECT pg_advisory_xact_lock(179223844, 7341)')
            if initialize:
                conn.execute('CREATE SCHEMA IF NOT EXISTS dmd_private')
                conn.execute('REVOKE ALL ON SCHEMA dmd_private FROM PUBLIC')
            conn.execute('SET LOCAL search_path TO dmd_private, pg_catalog')
            yield Connection(conn)
def init(url, schema):
    with connect(url, initialize=True) as c:
        for statement in schema.split(';'):
            if statement.strip(): c.execute(statement)
