"""One SQLite file or PostgreSQL schema per institution. Time is UTC epoch seconds."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from tempfile import TemporaryDirectory
from threading import RLock
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet
from dotenv import load_dotenv
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
if os.getenv("PRESENZA_ENV") != "preview":
    load_dotenv(ROOT / ".env")
PREVIEW = os.getenv("PRESENZA_ENV") == "preview"
DATA = Path(os.getenv("PRESENZA_DATA", ROOT / "data")).resolve()
LOCAL = os.getenv("PRESENZA_ENV", "local") == "local"
ORIGIN = os.getenv("PRESENZA_ORIGIN", "http://127.0.0.1:8000").rstrip("/")
PG = os.getenv("PRESENZA_DATABASE_URL")
MIGRATE = os.getenv("PRESENZA_MIGRATE_URL") or PG
LOOPBACK = ORIGIN in {"http://127.0.0.1:8000", "http://localhost:8000"}
if PREVIEW:
    if not LOOPBACK and not re.fullmatch(r"https://[a-z0-9.-]+", ORIGIN):
        raise RuntimeError("A preview needs a loopback address or an HTTPS domain.")
    if any(os.getenv(k) for k in ("PRESENZA_SMTP_HOST", "PRESENZA_FROM", "PRESENZA_KEY",
                                  "PRESENZA_DATABASE_URL", "PRESENZA_MIGRATE_URL")):
        raise RuntimeError("Remove real database, mail and key settings before using preview mode.")
    _temporary = TemporaryDirectory(prefix="presenza-preview-")
    DATA = Path(_temporary.name)
    _preview_key = Fernet.generate_key()
    LOCAL = LOOPBACK
if not PREVIEW and not LOCAL and (not PG or os.getenv("PRESENZA_MIGRATE_URL") and os.getenv("PRESENZA_MODE") != "operator"):
    raise RuntimeError("Hosted mode needs a dedicated PostgreSQL runtime URL. Keep migration access operator-only.")
if not PREVIEW and not LOCAL and (not ORIGIN.startswith("https://") or not os.getenv("PRESENZA_KEY")
                  or not os.getenv("PRESENZA_SMTP_HOST") or not os.getenv("PRESENZA_FROM")):
    raise RuntimeError("Configure HTTPS origin, key and mail for hosted environments.")
if LOCAL and not LOOPBACK:
    raise RuntimeError("Local mode requires a loopback origin on port 8000.")


def now():
    return int(time.time())


def uid():
    return uuid4().hex


def require(ok, message="Access denied.", status=403):
    if not ok:
        raise HTTPException(status, message)


def workspace(value):
    require(re.fullmatch(r"[a-z][a-z0-9-]{2,31}", value), "Invalid institution code.", 400)
    return value


def key():
    if PREVIEW:
        return _preview_key
    secret = os.getenv("PRESENZA_KEY")
    if secret:
        return secret.encode()
    DATA.mkdir(exist_ok=True, parents=True, mode=0o700)
    f = DATA / ".key"
    if not f.exists():
        try:
            with f.open("xb") as stream:
                f.chmod(0o600)
                stream.write(Fernet.generate_key())
        except FileExistsError:
            pass
    return f.read_bytes().strip()


def digest(value):
    return hmac.new(key(), value.encode(), hashlib.sha256).hexdigest()


def vault(org, purpose):
    raw = bytes.fromhex(digest(f"vault:{org}:{purpose}"))
    return Fernet(base64.urlsafe_b64encode(raw))


class Store:
    def __init__(self, conn, org):
        self.conn, self.org = conn, org

    def execute(self, sql, args=()):
        return self.conn.execute(sql.replace("?", "%s") if PG else sql, args)

    def one(self, sql, args=(), *, required=False):
        row = self.execute(sql, args).fetchone()
        if required:
            require(row, "Item not found.", 404)
        return dict(row) if row else None

    def rows(self, sql, args=()):
        return [dict(row) for row in self.execute(sql, args)]

    def log(self, actor, event, obj="", **details):
        self.execute("INSERT INTO audit VALUES (?,?,?,?,?,?)",
                     (uid(), actor, event, obj, json.dumps(details), now()))

    def notify(self, person, body):
        self.execute("INSERT INTO notifications(id,person,body,created) VALUES (?,?,?,?)",
                     (uid(), person, body, now()))


def migrate(db):
    db.execute("CREATE TABLE IF NOT EXISTS versions (version TEXT PRIMARY KEY)")
    for file in sorted((ROOT / "database").glob("[0-9]*.sql")):
        if db.one("SELECT 1 FROM versions WHERE version=?", (file.name,)):
            continue
        for statement in file.read_text(encoding="utf-8").split(";"):
            if not statement.strip():
                continue
            db.execute(statement)
            if PG and (m := re.match(r"\s*CREATE TABLE (\w+)", statement)):
                table = m.group(1)
                db.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
                db.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
                # Policy constant comes from the strict workspace allowlist, never raw SQL input.
                cond = f"current_setting('presenza.org', true) = '{db.org}'"
                db.execute(f"CREATE POLICY isolation ON {table} USING ({cond}) WITH CHECK ({cond})")
        db.execute("INSERT INTO versions VALUES (?)", (file.name,))


# Avoid thundering-herd retries in SQLite's busy handler. The database still
# arbitrates across processes. Fixed stripes bound memory regardless of input.
_writers = [RLock() for _ in range(128)]


@contextmanager
def database(org, write=False, setup=False):
    if not PG and (write or setup):
        with _writers[hash(org) % len(_writers)]:
            with _transaction(org,write,setup) as db:
                yield db
    else:
        with _transaction(org,write,setup) as db:
            yield db


@contextmanager
def _transaction(org, write=False, setup=False):
    org = workspace(org)
    if PG:
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(MIGRATE if setup else PG, row_factory=dict_row)
    else:
        DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = DATA / f"org-{org}.sqlite3"
        require(setup or path.is_file(), "Institution not found.", 404)
        conn = sqlite3.connect(path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
    db = Store(conn, org)
    try:
        if PG:
            schema = 'p_' + org.replace('-', '_')
            if setup:
                db.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
            else:
                role = db.one("SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user")
                require(not (role["rolsuper"] or role["rolbypassrls"]), "Unsafe runtime role.", 503)
                require(db.one("SELECT 1 FROM pg_namespace WHERE nspname=?", (schema,)),
                        "Institution not found.", 404)
            db.execute(f'SET LOCAL search_path TO "{schema}",pg_catalog')
            db.execute("SELECT set_config('presenza.org',?,true)", (org,))
            if write or setup:
                db.execute("SELECT pg_advisory_xact_lock(hashtext(?))", ("presenza:" + org,))
        else:
            db.execute("PRAGMA foreign_keys=ON")
            if setup:
                db.execute("PRAGMA journal_mode=WAL")
            db.execute("BEGIN IMMEDIATE" if write or setup else "BEGIN")
        if setup:
            migrate(db)
        yield db
        conn.commit()
    except Exception as err:
        conn.rollback()
        if isinstance(err, sqlite3.IntegrityError) or (PG and isinstance(err, psycopg.IntegrityError)):
            raise HTTPException(409, "Duplicate or conflicting entry. Refresh and try again.") from err
        raise
    finally:
        conn.close()
