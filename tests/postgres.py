"""Use only on the ephemeral CI PostgreSQL cluster. No external DSN accepted."""
import os
import secrets
from pathlib import Path
import tempfile

if os.getenv("GITHUB_ACTIONS") != "true":
    raise SystemExit("This smoke test requires the CI PostgreSQL service.")
import psycopg
from psycopg import sql

DSN="postgresql://postgres@127.0.0.1:5432/presenza_test"
password=secrets.token_hex(20)
with psycopg.connect(DSN) as conn:
    conn.execute(sql.SQL("CREATE ROLE presence_api LOGIN PASSWORD {}").format(sql.Literal(password)))
os.environ.update(PRESENZA_DATABASE_URL="postgresql://presence_api:"+password+"@127.0.0.1:5432/presenza_test",
                  PRESENZA_MIGRATE_URL=DSN,PRESENZA_ENV="local",PRESENZA_SMTP_HOST="",
                  PRESENZA_ORIGIN="http://127.0.0.1:8000",PRESENZA_KEY="")
from backend import core
from backend.identity import provision
from backend.main import app
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as tmp:
    core.DATA=Path(tmp)
    for org in ("first","second"):
        provision(org,org,"admin@example.org",org,password)
        with psycopg.connect(DSN) as conn:
            conn.execute(f"GRANT USAGE ON SCHEMA p_{org} TO presence_api")
            conn.execute(f"GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA p_{org} TO presence_api")
    with core.database("first") as db:
        assert db.one("SELECT name FROM people")["name"]=="first"
        assert not db.one("SELECT name FROM p_second.people")
    with TestClient(app,base_url=core.ORIGIN,headers={"origin":core.ORIGIN,"x-presenza":"1"}) as client:
        client.post("/api/login",json=dict(org="first",email="admin@example.org",password=password)).raise_for_status()
        client.get("/api/admin").raise_for_status()
        cid=client.post("/api/classes",json=dict(name="Test",subject="Science")).json()["id"]
        client.post("/api/lectures",json=dict(class_id=cid,title="Week one",request_id=core.uid(),
                    method="review",minutes=10)).raise_for_status()
        client.get("/api/stats").raise_for_status()
        assert len(client.get("/api/lectures").json())==1
    print("PASS: isolated schemas, RLS, non-owner authentication, class, session and summary")
