"""Contract checks use only synthetic vectors and stubbed camera inference."""
from unittest.mock import patch
import numpy as np
from ai_engine import vision
from .base import Case,core


class Consent(Case):
    def setUp(self):
        super().setUp()
        self.post(self.admin,"policy",name="Demo",retention=30,target=75,zone="Asia/Kolkata",biometrics=True)
        self.post(self.client(),"register",email="student@example.org",org="demo")
        self.activate("student")
        self.student=self.login("student")
        self.pid=self.student.get("/api/me").json()["user"]["id"]
        self.course=self.post(self.admin,"classes",name="Class",subject="Stats")
        self.post(self.student,"join",code=self.course["code"])
        self.post(self.admin,"classes/"+self.course["id"]+"/members/"+self.pid,approved=True)
        self.lid=self.post(self.admin,"lectures",class_id=self.course["id"],title="Lab",method="review",
                           minutes=20,request_id=core.uid())["id"]
        self.enterContext(patch.object(vision,"available",return_value=True))
        self.enterContext(patch.object(vision,"policy",return_value={"threshold":.8,"margin":.15}))
        self.enterContext(patch.object(vision,"decode",return_value=None))
        self.frames=[dict(vector=vision.unit([1.,i/10]),yaw=0) for i in [0,1,2]]
        self.frame_patch=self.enterContext(patch.object(vision,"single",side_effect=self.frames))

    def enroll(self):
        body=dict(samples=["sample1","sample2","sample3"],adult=True,consent=True)
        result=self.student.post("/api/biometrics/face/enroll",json={**body,"adult":False})
        self.assertEqual(result.status_code,403)
        self.post(self.student,"biometrics/face/enroll",**body)
        self.assertEqual(self.admin.get("/api/admin").json()["pending"][0]["person"],self.pid)
        self.post(self.admin,"biometrics/face/approve/"+self.pid)

    def test_photo_never_marks_and_deletion(self):
        self.enroll()
        with core.database("demo") as db:
            template=db.one("SELECT ciphertext FROM templates")["ciphertext"]
            self.assertNotIn("[",template)
        with patch.object(vision,"extract",return_value=([dict(self.frames[0],reason="",box=[0,0,1,1])],{})):
            result=self.post(self.admin,"photos/"+self.lid,image="synthetic",all_consented=True)
            self.assertEqual(result["faces"][0]["student"],self.pid)
            self.assertNotIn("vector",result["faces"][0])
            self.assertIsNone(self.student.get("/api/lectures").json()[0]["status"])
            self.post(self.student,"biometrics/face/revoke")
            result=self.post(self.admin,"photos/"+self.lid,image="synthetic",all_consented=True)
            self.assertNotIn("student",result["faces"][0])
        with core.database("demo") as db:
            self.assertFalse(db.one("SELECT 1 FROM templates"))
            self.assertTrue(db.one("SELECT revoked FROM consent")["revoked"])

    def test_challenge_bound_to_session(self):
        self.enroll()
        challenge=self.post(self.student,"challenge/"+self.lid)
        self.frames[1]["yaw"]=.3 if challenge["action"]=="left" else -.3
        self.frame_patch.side_effect=self.frames
        url="challenge/"+self.lid+"/verify"
        body=dict(id=challenge["id"],frames=["a","b","c"])
        another_session = self.login("student")
        self.assertEqual(another_session.post("/api/"+url,json=body).status_code,404)
        self.assertEqual(self.post(self.student,url,**body)["status"],"Pending verification")
        self.assertEqual(self.student.post("/api/"+url,json=body).status_code,404)
