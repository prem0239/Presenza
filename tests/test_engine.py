import base64
import io
import unittest
import wave

import numpy as np
from PIL import Image
from ai_engine import audio,vision
from backend.reports import metrics,render
from .base import Case


class Algorithms(unittest.TestCase):
    def test_one_to_one_reject_and_no_policy(self):
        scores = np.array([[.90,.82],[.92,.20],[.3,.25],[.84,.82]])
        a = vision.assign(scores,["a","b"],dict(threshold=.75,margin=.05))
        self.assertEqual([r["category"] for r in a],["review","match","unknown","review"])
        self.assertFalse(any("student" in f for f in vision.assign(scores,["a","b"],None)))
        self.assertEqual(vision.assign(np.array([[.9]]),["a"],dict(threshold=.75,margin=.05))[0]["student"],"a")

    def test_vectors_and_overlap(self):
        self.assertTrue(np.allclose(vision.scores([[2,0]], {"a":[[0,1],[1,0]],"b":[[-1,0]]}),[[1,-1]]))
        self.assertRaises(ValueError,vision.unit,[0,0])
        self.assertEqual(len(vision.nms([[0,0,60,60,.95],[1,1,62,63,.9],[80,80,65,65,.85]])),2)
        self.assertGreater(len(list(vision.windows(np.zeros((2500,3000,3),dtype=np.uint8)))),2)

    def test_inputs(self):
        b = io.BytesIO()
        Image.new("RGB",(240,160)).save(b,"PNG")
        self.assertEqual(vision.decode(base64.b64encode(b.getvalue())).shape,(160,240,3))
        self.assertRaises(ValueError,vision.decode,"nonimage")
        out = io.BytesIO()
        with wave.open(out,"wb") as f:
            f.setparams((1,2,16000,0,"NONE","NONE"))
            f.writeframes(bytes(16000*6))
        self.assertRaises(ValueError,audio.samples,base64.b64encode(out.getvalue()))

    def test_calculator(self):
        self.assertEqual(metrics(7,10,75)["needed"],2)
        self.assertIsNone(metrics(7,10,100)["needed"])
        self.assertEqual(metrics(9,10,75,2,2)["projected"],75)
        self.assertEqual(metrics(9,10,75)["can_miss"],2)
        self.assertIsNone(metrics(0,0,75)["rate"])

    def test_export_safety(self):
        self.assertIn(b"'=2+",render([["=2+2"]],"csv")[0])


class Settings(Case):
    def test_admin(self):
        self.assertFalse(self.admin.get("/api/me").json()["vision"])
        self.post(self.admin,"import",content="name,email\nOne,one@example.org\n")
        self.assertEqual(len(self.admin.get("/api/admin").json()["people"]),2)
        self.post(self.admin,"policy",target=85,zone="Asia/Kolkata",retention=45,name="Test")
        self.assertEqual(self.admin.get("/api/stats").json()["summary"]["target"],85)
        for fmt,magic in (("pdf",b"%PDF"),("xlsx",b"PK"),("csv",b"\xef\xbb\xbf")):
            self.assertTrue(self.admin.get("/api/export/"+fmt).content.startswith(magic))


class Evaluation(unittest.TestCase):
    def test_threshold_fit_and_wrong_id(self):
        from scripts.evaluate import fit,evaluate_trials,trials
        data=np.array([[.94,.3,1,1],[.87,.2,1,1],[.78,.1,0,0],[.91,.01,1,0]])
        threshold,margin=fit(data,0)
        point=evaluate_trials(data,threshold,margin)
        self.assertEqual(point["counts"]["known_correct"],2)
        self.assertEqual(point["far"],0)
        self.assertEqual(point["wrong_id_rate"],0)
        self.assertRaises(ValueError,trials,[])
