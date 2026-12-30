"""Run this module in its own interpreter to exercise the HTTPS-only demo service."""
import os
import unittest
from unittest.mock import patch

origin = "https://demo.example.org"
os.environ.update(PRESENZA_ENV="preview", PRESENZA_ORIGIN=origin, PRESENZA_DATABASE_URL="",
                  PRESENZA_MIGRATE_URL="", PRESENZA_KEY="", PRESENZA_SMTP_HOST="", PRESENZA_FROM="")
from fastapi.testclient import TestClient
from backend.main import app, windows
from backend import preview, core, identity


def new():
    return TestClient(app, base_url=origin, headers={"origin": origin, "x-presenza": "1"})


class Preview(unittest.TestCase):
    def setUp(self):
        windows.clear()
        self.teacher = new()
        self.enter(self.teacher, "teacher")

    def enter(self, client, role):
        response = client.post("/api/demo/start", json={"role": role})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("Secure", response.headers["set-cookie"])
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertEqual(client.get("/api/me").json()["user"]["role"], role)

    def test_demo_protection(self):
        self.enter(self.teacher, "admin")
        client = self.teacher
        self.assertEqual(client.get("/api/admin").status_code, 200)
        self.assertEqual(client.get("/api/config").json(), {"preview": True, "local_mail": False})
        self.assertIn("camera=()", client.get("/").headers["permissions-policy"])
        self.assertEqual(client.post("/api/demo/start", json={"role":"superadmin"}).status_code, 422)
        self.assertEqual(client.post("/api/demo/start", headers={"origin":"https://wrong.example"},
                                     json={"role":"teacher"}).status_code, 403)
        for p in ["people", "import", "register", "activate", "profile", "recover", "login", "mfa",
                  "biometrics/face", "institutions", "policy", "photos", "challenge", "passkeys/start"]:
            self.assertIn(client.post("/api/"+p, json={}).status_code, [404,405], p)
        self.assertEqual(client.post("/api/demo/start", content=b" "*16385).status_code, 413)

    def test_classroom(self):
        c, visitor = self.teacher, new()
        self.enter(visitor, "teacher")
        self.assertLessEqual(c.get("/api/stats").json()["below_target"], 12)
        cid = c.get("/api/classes").json()["classes"][0]["id"]
        lecture = c.post("/api/lectures", json={"method": "qr", "title": "Demo class",
                        "class_id": cid, "request_id":core.uid(), "minutes": 30}).json()
        path = "/api/lectures/"+lecture["id"]
        self.assertEqual(visitor.get(path+"/roll").status_code, 404)
        original = c.cookies[identity.COOKIE]
        with patch("backend.attendance.now", return_value=core.now()):
            code = c.get(path+"/qr").json()["code"]
            self.enter(c,"student")
            self.assertEqual(c.get(path+"/qr").status_code, 403)
            other = new()
            other.cookies.set(identity.COOKIE,original)
            self.assertEqual(other.get("/api/me").status_code,401)
            self.assertEqual(c.post(path+"/checkin",json={"code":code}).json()["status"], "Present")
        self.enter(c, "teacher")
        self.assertEqual(c.get(path+"/roll").json()["people"][0]["status"], "Present")
        self.assertIn("Demo class",c.get("/api/export/csv").text)
        self.assertNotIn("Demo class",visitor.get("/api/export/csv").text)
        self.assertEqual(c.post("/api/logout",json={}).status_code,200)
        self.assertEqual(c.get("/api/me").status_code,401)
        self.enter(c,"teacher")
        self.assertNotIn("Demo class",c.get("/api/export/csv").text)

    def test_phone_bound_to_one_fictional_student(self):
        from backend import attendance
        from base64 import b64decode
        from importlib.util import find_spec
        c, phone = self.teacher, new()
        cid = c.get("/api/classes").json()["classes"][0]["id"]
        lid = c.post("/api/lectures", json={"method": "qr", "title": "Phone demo",
                     "class_id": cid, "request_id":core.uid(), "minutes":30}).json()["id"]
        path = "/api/demo/"+lid+"/screen"
        with patch.object(attendance, "qr_png", wraps=attendance.qr_png) as qr:
            screen = c.get(path).json()
            link = qr.call_args.args[0]
        self.assertTrue(link.startswith(origin+"/#check/"))
        self.assertTrue(screen["paired"])
        if find_spec("cv2"):
            import cv2
            import numpy as np
            image = cv2.imdecode(np.frombuffer(b64decode(screen["image"]),np.uint8),0)
            self.assertEqual(cv2.QRCodeDetector().detectAndDecode(image)[0],link)
        ticket = dict(token=link.split("#check/")[1])
        check = "/api/demo/checkin"
        self.assertEqual(phone.post(check,json=dict(token="x")).status_code,403)
        self.assertEqual(phone.post(check,json={**ticket, "lecture":core.uid()}).status_code,422)
        with patch("backend.preview.now",return_value=core.now()+61):
            self.assertEqual(phone.post(check,json=ticket).status_code,403)
        for _ in range(2):
            self.assertEqual(phone.post(check,json=ticket).json(), {"status":"Present"})
        self.assertEqual(phone.get("/api/me").status_code,401)
        self.assertEqual(c.get(path).json()["status"], "Present")
        roster = c.get("/api/lectures/"+lid+"/roll").json()["people"]
        self.assertEqual([p["name"] for p in roster if p["status"]],["Learner 01"])
        self.assertEqual(c.post("/api/lectures/"+lid+"/close",json={}).status_code,200)
        self.assertEqual(phone.post(check,json=ticket).status_code,409)

    def test_expiry(self):
        client = self.teacher
        org = client.get("/api/me").json()["org"]["id"]
        self.assertTrue((core.DATA / f"org-{org}.sqlite3").exists())
        preview.expires[org] = core.now()-1
        self.assertEqual(client.get("/api/me").status_code,401)
        self.enter(client,"student")
        self.assertFalse((core.DATA / f"org-{org}.sqlite3").exists())

    def test_demo_assignment(self):
        c = self.teacher
        response = c.get("/api/demo/lab").json()["rows"]
        self.assertEqual([x["category"] for x in response], ["match","review","review","match","unknown"])
        self.assertEqual(response[1]["reason"], "Competing match")
        self.assertEqual(response[2]["reason"], "Small margin")
        self.assertFalse(any("student" in r for r in c.get("/api/demo/lab?threshold=95").json()["rows"]))
        self.assertEqual(c.get("/api/demo/lab?threshold=0").status_code,422)


if __name__ == "__main__":
    unittest.main()
