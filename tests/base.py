import os
import re
import secrets
import tempfile
import unittest
from pathlib import Path

# Never point the test suite at operator data or a mail server.
os.environ.update(PRESENZA_ENV="local", PRESENZA_DATABASE_URL="", PRESENZA_SMTP_HOST="",
                  PRESENZA_ORIGIN="http://127.0.0.1:8000", PRESENZA_KEY="")
from fastapi.testclient import TestClient
from backend import core, identity
from backend.main import app, windows


class Case(unittest.TestCase):
    def setUp(self):
        windows.clear()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        core.DATA = Path(tmp.name)
        self.pw = secrets.token_urlsafe(20)
        identity.provision("demo", "Demo", "admin@example.org", "Admin", self.pw)
        self.admin = self.login("admin")

    def client(self):
        return TestClient(app, base_url=core.ORIGIN, headers={"origin": core.ORIGIN, "x-presenza": "1"})

    def login(self, name, org="demo", otp=""):
        client = self.client()
        self.post(client, "login", org=org, email=name+"@example.org", password=self.pw, otp=otp)
        return client

    def post(self, client, path, **data):
        result = client.post("/api/"+path, json=data)
        self.assertEqual(result.status_code, 200, f"{path} {result.text[:150]}")
        return result.json()

    def activate(self, name):
        message = max((core.DATA/"outbox").glob("*.eml"), key=lambda f: f.stat().st_mtime_ns)
        code = re.search(r"is (\d{8})", message.read_text()).group(1)
        return self.post(self.client(), "activate", org="demo", email=name+"@example.org",
                         password=self.pw, name=name.title(), code=code)
