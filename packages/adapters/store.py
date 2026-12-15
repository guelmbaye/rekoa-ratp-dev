"""G3a database boundary. PostgreSQL is target; SQLite is a local test adapter only.
All commands and account changes acquire a common transactional lock. This deliberately
serializes the synthetic pilot core; no model or network operation under that lock.
"""
from contextlib import contextmanager
from pathlib import Path
import sqlite3, re

class Database:
    def __init__(self, location, *, postgres=False, schema='public'):
        self.location=str(location); self.postgres=postgres; self.schema=schema
        if not re.fullmatch(r'[a-z][a-z0-9_]{0,50}',schema): raise ValueError('invalid schema')
        if not postgres and self.location==':memory:': raise ValueError('use file-backed test database')
    def connect(self):
        if self.postgres:
            import psycopg
            return psycopg.connect(self.location, connect_timeout=5, options=f'-c search_path={self.schema} -c lock_timeout=5000 -c statement_timeout=15000')
        c=sqlite3.connect(self.location, timeout=10, isolation_level=None)
        c.execute('PRAGMA foreign_keys=ON'); return c
    def sql(self,c,query,args=()):
        return c.execute(query.replace('?', '%s') if self.postgres else query,args)
    def migrate(self):
        root=Path(__file__).resolve().parents[2]; c=self.connect()
        try:
            if self.postgres:
                c.execute('SELECT pg_advisory_xact_lock(7265104)')
            else: c.execute('BEGIN IMMEDIATE')
            for stmt in (root/'migrations/001_core.sql').read_text(encoding='utf-8').split(';'):
                if stmt.strip(): c.execute(stmt)
            c.commit()
        except BaseException:
            c.rollback(); raise
        finally: c.close()
    @contextmanager
    def transaction(self):
        c=self.connect()
        try:
            if self.postgres:
                row=c.execute('SELECT id FROM transaction_mutex WHERE id=1 FOR UPDATE').fetchone()
                if row!=(1,): raise RuntimeError('transaction mutex unavailable')
            else:
                c.execute('BEGIN IMMEDIATE')
                if c.execute('SELECT id FROM transaction_mutex WHERE id=1').fetchone()!=(1,): raise RuntimeError('transaction mutex unavailable')
            yield c
            c.commit()
        except BaseException:
            c.rollback(); raise
        finally: c.close()
