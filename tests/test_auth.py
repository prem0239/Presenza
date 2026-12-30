import sqlite3
from .base import Case, core, identity
from backend.manage import backup, drill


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
            self.assertEqual(len(db.rows("select * from versions")), len(list((core.ROOT/"database").glob("[0-9]*.sql"))))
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

    def test_passkey_prompt_binding(self):
        from backend.passkeys import PENDING, consume, encode
        from starlette.requests import Request
        from fastapi import HTTPException
        token = core.uid()
        request = Request({"type":"http","headers":[(b"cookie",(PENDING+"="+token).encode())]})
        with core.database("demo",write=True) as db:
            db.execute("INSERT INTO passkey_prompts VALUES(?,?,?,?,?)",
                       (core.digest(token),encode(b"test"),"register","browser",core.now()+60))
        for purpose,binding in (("login",""),("register","stranger")):
            with self.assertRaises(HTTPException):
                consume("demo",purpose,binding,request)
        self.assertEqual(consume("demo","register","browser",request),b"test")
        with self.assertRaises(HTTPException):
            consume("demo","register","browser",request)

    def test_recovery_disables_passkeys(self):
        with core.database("demo",write=True) as db:
            person = db.one("SELECT id FROM people")["id"]
            db.execute("INSERT INTO passkeys VALUES(?,?,?,?,?,?,?,NULL)",
                       (core.uid(),person,"Sample","sample-id","sample-key",1,core.now()))
        self.post(self.client(),"recover",org="demo",email="admin@example.org")
        self.activate("admin")
        with core.database("demo") as db:
            self.assertFalse(db.one("SELECT * FROM passkeys"))

    def test_restore_drill_leaves_live_access_unchanged(self):
        self.post(self.admin,"classes",name="A",subject="Statistics")
        self.assertEqual(drill("demo")["classes"],1)
        self.assertEqual(self.admin.get("/api/me").status_code,200)
        self.assertFalse(list(core.DATA.glob("tmp*")))

    def test_backup(self):
        dest = core.DATA/"backup"
        backup("demo", dest)
        db = sqlite3.connect(dest)
        self.assertEqual(db.execute("select name from institution").fetchone()[0], "Demo")
        db.close()
