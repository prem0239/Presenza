import sqlite3
from .base import Case, core, identity
from backend.manage import backup


class Authentication(Case):
    def test_browser_boundary(self):
        res = self.admin.post("/api/logout", headers={"origin": "https://example.org"}, json={})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(self.admin.get("/health").json()["status"], "ok")
        self.assertEqual(self.admin.get("/api/config").headers["x-frame-options"], "DENY")

    def test_expiry_and_org(self):
        identity.provision("other", "Other", "admin@example.org", "Other", self.pw)
        with core.database("demo", setup=True) as db:
            self.assertFalse(db.rows("pragma foreign_key_check"))
            self.assertEqual(len(db.rows("select * from versions")), 2)
            db.execute("UPDATE credentials SET expires=0")
        self.assertEqual(self.admin.post("/api/logout", json={}).status_code, 401)
        temp = self.login("admin")
        token = temp.cookies.get(identity.COOKIE)
        temp.cookies.clear()
        temp.cookies.set(identity.COOKIE, token.replace("demo.", "other."))
        self.assertEqual(temp.post("/api/logout", json={}).status_code, 401)

    def test_email_and_revoke(self):
        self.post(self.client(), "register", org="demo", email="student@example.org")
        self.activate("student")
        previous = self.login("student")
        self.post(self.client(), "recover", org="demo", email="student@example.org")
        self.activate("student")
        self.assertEqual(previous.post("/api/logout", json={}).status_code, 401)
        other = self.login("admin")
        self.post(self.admin, "logout?everywhere=true")
        self.assertEqual(other.post("/api/logout", json={}).status_code, 401)

    def test_lockout_no_role_input(self):
        payload = dict(org="demo", email="admin@example.org", password="wrong")
        for _ in range(5):
            self.assertEqual(self.client().post("/api/login", json=payload).status_code, 401)
        payload.update(password=self.pw)
        self.assertEqual(self.client().post("/api/login", json=payload).status_code, 401)
        self.assertEqual(self.client().post("/api/register", json={**payload,"role":"admin"}).status_code, 422)

    def test_mfa_replay(self):
        uri = self.post(self.admin, "mfa", action="begin", password=self.pw)["uri"]
        key = uri.split("secret=")[1].split("&")[0]
        otp = identity.totp(key, core.now()//30)
        self.post(self.admin, "mfa", action="enable", password=self.pw, otp=otp)
        payload = dict(org="demo", email="admin@example.org", password=self.pw, otp=otp)
        self.assertEqual(self.client().post("/api/login", json=payload).status_code, 401)
        self.login("admin", otp=identity.totp(key, core.now()//30+1))

    def test_backup(self):
        dest = core.DATA/"backup"
        backup("demo", dest)
        db = sqlite3.connect(dest)
        self.assertEqual(db.execute("select name from institution").fetchone()[0], "Demo")
        db.close()
