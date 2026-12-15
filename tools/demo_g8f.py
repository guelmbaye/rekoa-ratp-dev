"""Disposable synthetic demo backend. PostgreSQL requires a dedicated temporary DB."""
from contextlib import contextmanager
from pathlib import Path
import tempfile,uuid
from packages.adapters.store import Database
from packages.application.escalation_g8f import EscalationService as WorkspaceService
ROOT=Path(__file__).resolve().parents[1]
@contextmanager
def demo(dsn=None):
    with tempfile.TemporaryDirectory(prefix='rekoa-g4b-') as tmp:
        schema=None
        if dsn:
            import psycopg
            schema='rekoa_test_'+uuid.uuid4().hex
            with psycopg.connect(dsn,connect_timeout=5,autocommit=True) as c:
                c.execute('CREATE SCHEMA '+schema)
            db=Database(dsn,postgres=True,schema=schema)
        else: db=Database(Path(tmp)/'demo.db')
        try:
            s=WorkspaceService(db,ROOT);s.migrate();tokens={}
            for name,grants in [('AGENT-A',['READ','CHECK','GUIDE']),('LECTEUR-A',['READ']),('AUTHOR-A',['READ','AUTHOR']),('APPROVER-A',['READ','APPROVE']),('PUBLISHER-A',['READ','PUBLISH'])]:
                tokens[name]=s.provision(name,['R-A'],grants)
            yield s,tokens
        finally:
            if schema:
                with psycopg.connect(dsn,connect_timeout=5,autocommit=True) as c:c.execute('DROP SCHEMA '+schema+' CASCADE')
