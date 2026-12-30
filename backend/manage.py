"""Operator-only provisioning and retention. Invoke from the project root."""
import argparse
import getpass
from contextlib import closing
import os
import sqlite3
import tempfile
from pathlib import Path

from . import core
from .core import database, now, workspace
from .identity import provision


def purge(db):
    db.execute("DELETE FROM credentials WHERE expires<=?", (now(),))
    db.execute("DELETE FROM passkey_prompts WHERE expires<=?", (now(),))
    db.execute("DELETE FROM challenges WHERE expires<=?", (now(),))
    db.execute("""DELETE FROM templates WHERE consent_id IN
               (SELECT id FROM consent WHERE revoked IS NOT NULL OR expires<=?)""", (now(),))
    days = db.one("SELECT retention FROM institution", required=True)["retention"]
    for table in ("recognition", "notifications"):
        db.execute(f"DELETE FROM {table} WHERE created<?", (now()-days*86400,))
    db.log(None, "Retention job ran")


def backup(org, path):
    if core.PG:
        raise SystemExit("Use pg_dump for PostgreSQL.")
    with path.open("xb"):
        path.chmod(0o600)
    try:
        with database(org) as db:
            target = sqlite3.connect(path)
            try:
                db.conn.backup(target)
                if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Backup integrity check failed.")
            finally:
                target.close()
    except Exception:
        path.unlink(missing_ok=True)
        raise


def drill(org):
    """Test the complete SQLite backup and migration path without replacing a live file."""
    if core.PG or core.PREVIEW:
        raise SystemExit("The drill needs a persistent local SQLite workspace.")
    with tempfile.TemporaryDirectory(dir=core.DATA) as folder:
        copy = Path(folder) / "snapshot.sqlite3"
        backup(org, copy)
        with closing(sqlite3.connect(copy.resolve().as_uri()+"?mode=ro", uri=True)) as snapshot:
            with closing(sqlite3.connect(":memory:")) as restored:
                restored.row_factory = sqlite3.Row
                snapshot.backup(restored)
                db = core.Store(restored,org)
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                core.migrate(db)
                if db.one("SELECT id FROM institution", required=True)["id"] != org:
                    raise RuntimeError("Wrong institution in backup.")
                if db.rows("PRAGMA foreign_key_check") or restored.execute(
                        "PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Restored snapshot failed integrity checks.")
                counts = {}
                for table in ("people","classes","lectures","marks","audit"):
                    query = f"SELECT COUNT(*) FROM {table}"
                    counts[table] = restored.execute(query).fetchone()[0]
                    if counts[table] != snapshot.execute(query).fetchone()[0]:
                        raise RuntimeError("Count changed during restore.")
                for table in ("credentials","challenges","passkey_prompts"):
                    db.execute(f"DELETE FROM {table}")
                restored.commit()
        return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["init", "migrate", "purge", "backup", "key", "demo", "drill"])
    parser.add_argument("org", nargs="?", default="campus")
    parser.add_argument("--operator", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    org = workspace(args.org)
    if args.command == "key":
        # Append instead of displaying private keys in a terminal or history.
        file = core.ROOT / ".env"
        if os.getenv("PRESENZA_KEY"):
            raise SystemExit("A key is configured. No change.")
        if (core.DATA / ".key").exists():
            raise SystemExit("A local key exists. Preserve it and migrate it securely before hosting.")
        with file.open("a") as stream:
            file.chmod(0o600)
            stream.write("\nPRESENZA_KEY=" + core.Fernet.generate_key().decode() + "\n")
    elif args.command == "init":
        provision(org, input("Institution name > "), input("Verified admin email > "),
                  input("Admin name > "), getpass.getpass("Passphrase (15+ characters) > "),
                  "superadmin" if args.operator else "admin")
    elif args.command == "demo":
        from .demo import seed
        seed(org)
    elif args.command == "drill":
        print("Restore verification passed", drill(org))
    elif args.command == "backup":
        if not args.output:
            parser.error("Provide --output outside the repository")
        backup(org, args.output)
    else:
        with database(org, setup=args.command == "migrate", write=True) as db:
            if args.command == "purge":
                purge(db)
        if args.command == "purge":
            for path in (core.DATA / "outbox").glob("*.eml"):
                if path.stat().st_mtime < now()-900:
                    path.unlink()
    print("Done.")


if __name__ == "__main__":
    main()
