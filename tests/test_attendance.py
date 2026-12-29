from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from .base import Case, core


class Attendance(Case):
    def setUp(self):
        super().setUp()
        for name in ("teacher","student"):
            self.post(self.admin,"people",name=name,email=name+"@example.org",role=name)
            self.activate(name)
        self.teacher = self.login("teacher")
        self.student = self.login("student")
        self.course = self.post(self.teacher,"classes",name="Section B",subject="AI")
        self.cid = self.course["id"]
        self.post(self.student,"join",code=self.course["code"])
        self.members = f"classes/{self.cid}/members"
        self.sid = self.teacher.get("/api/"+self.members).json()[0]["id"]
        self.post(self.teacher,self.members+"/"+self.sid,approved=True)
        self.form = dict(class_id=self.cid,title="Vision",method="review",minutes=10,request_id=core.uid())
        self.lid = self.post(self.teacher,"lectures",**self.form)["id"]
        self.path = "lectures/"+self.lid+"/"

    def test_concurrent(self):
        self.assertEqual(self.post(self.teacher,"lectures",**self.form)["id"],self.lid)
        with ThreadPoolExecutor(10) as pool:
            output = list(pool.map(lambda _: self.post(self.student,self.path+"checkin"),range(20)))
        self.assertEqual({r["revision"] for r in output},{1})
        with core.database("demo") as db:
            self.assertEqual(db.one("SELECT count(*) AS n FROM marks")["n"],1)
        self.post(self.teacher,self.path+"close")
        self.assertEqual(self.student.post("/api/"+self.path+"checkin",json={}).status_code,409)

    def test_scope(self):
        another = self.post(self.admin,"classes",name="Other",subject="Science")
        self.assertEqual(self.teacher.get("/api/classes/"+another["id"]+"/members").status_code,403)
        self.assertEqual(self.student.get("/api/"+self.members).status_code,403)
        self.assertEqual(self.student.get("/api/admin").status_code,403)
        self.assertNotIn("code", self.student.get("/api/classes").json()["classes"][0])
        self.assertEqual(self.student.post("/api/lectures",json=self.form).status_code,403)
        self.assertEqual(self.student.post("/api/"+self.path+"close",json={}).status_code,403)

    def test_roll_conflict_and_rollback(self):
        mark = dict(student=self.sid,revision=0,status="Present")
        data = dict(marks=[mark,{**mark,"student":core.uid()}],confirmed=True)
        url = "/api/"+self.path+"roll"
        self.assertEqual(self.teacher.post(url,json=data).status_code,409)
        self.assertIsNone(self.teacher.get(url).json()["people"][0]["status"])
        data["marks"] = [mark]
        self.assertEqual(self.teacher.post(url,json={**data,"confirmed":False}).status_code,422)
        self.post(self.teacher,self.path+"roll",**data)
        mark["status"] = "Absent"
        self.assertEqual(self.teacher.post(url,json=data).status_code,409)
        mark["revision"] = 1
        self.assertEqual(self.teacher.post(url,json=data).status_code,422)
        self.post(self.teacher,self.path+"roll",**data,reason="Checked register")
        self.assertEqual(self.student.get("/api/lectures").json()[0]["status"],"Absent")
        rid = self.post(self.student,"requests",lecture=self.lid,kind="correction",reason="In class")["id"]
        self.post(self.teacher,"requests/"+rid,approve=True,status="Late",reason="Arrived late",revision=2)
        self.assertEqual(self.student.get("/api/lectures").json()[0]["status"],"Late")

    def test_qr_and_expiry(self):
        with core.database("demo",write=True) as db:
            db.execute("UPDATE lectures SET method='qr'")
        with patch("backend.attendance.now",return_value=core.now()):
            qr = self.teacher.get("/api/"+self.path+"qr").json()
            self.assertGreater(len(qr["image"]),200)
            url = "/api/"+self.path+"checkin"
            self.assertEqual(self.student.post(url,json={"code":"123"}).status_code,403)
            self.assertEqual(self.post(self.student,self.path+"checkin",code=qr["code"])["status"],"Present")
        with patch("backend.attendance.now",return_value=core.now()+700):
            self.assertEqual(self.student.post(url,json={"code":qr["code"]}).status_code,409)
