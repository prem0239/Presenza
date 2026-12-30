"""Opt-in evidence. Enrollment and check-in never grant an authenticated session."""
import hashlib
import json
import secrets
from collections import Counter
from contextlib import contextmanager
from threading import BoundedSemaphore
from time import perf_counter

import numpy as np
from fastapi import APIRouter, Request
from pydantic import Field
from typing import Annotated, Literal

from ai_engine import vision, audio
from .attendance import lecture, live, student_checkin
from .core import HTTPException, digest, now, require, uid, vault
from .identity import ADMINS, MANAGERS, Form, access, cookie

router = APIRouter(prefix="/api")
Kind = Literal["face","voice"]
Payload = Annotated[str,Field(max_length=14_000_000)]
slots = BoundedSemaphore(2)


@contextmanager
def inference():
    require(slots.acquire(blocking=False), "Recognition busy. Retry shortly.", 503)
    try:
        yield
    except ValueError as exc:
        raise HTTPException(422, "Check sample quality, format and face count.") from exc
    except (ImportError, OSError, RuntimeError) as exc:
        raise HTTPException(503, "Model unavailable. Use the manual register.") from exc
    finally:
        slots.release()


def require_enabled(db,kind):
    org = db.one("SELECT * FROM institution",required=True)
    module = vision if kind=="face" else audio
    require(org["biometrics"] and module.available(), "Biometric evidence is unavailable.", 409)
    return org, module


def references(db,kind,version,lid=None,person=None,approved=True):
    sql = """SELECT t.* FROM templates t JOIN consent c ON c.id=t.consent_id JOIN people p
             ON p.id=t.person WHERE t.kind=? AND t.model=? AND c.revoked IS NULL AND c.expires>?
             AND p.active=1 AND p.role='student'"""
    args = [kind,version,now()]
    if approved:
        sql += " AND t.approved=1"
    if lid:
        sql += """ AND t.person IN (SELECT r.student FROM roll r JOIN lectures l ON l.id=r.lecture
                    JOIN enrollment e ON e.student=r.student AND e.class_id=l.class_id
                    WHERE r.lecture=? AND e.status='approved')"""
        args.append(lid)
    if person:
        sql += " AND t.person=?"
        args.append(person)
    result = {}
    for t in db.rows(sql,args):
        key = vault(db.org,kind+":"+t["person"]+":"+version)
        result[t["person"]] = np.asarray(json.loads(key.decrypt(t["ciphertext"])),dtype=np.float32)
    return result


def revoke(db,person,kind):
    db.execute("UPDATE consent SET revoked=? WHERE person=? AND kind=? AND revoked IS NULL",
               (now(),person,kind))
    db.execute("DELETE FROM templates WHERE person=? AND kind=?", (person,kind))
    db.log(person,"Removed "+kind+" template",person)


class Enroll(Form):
    samples: list[Payload] = Field(min_length=3,max_length=3)
    consent: bool
    adult: bool


@router.post("/biometrics/{kind}/enroll")
def enroll(kind: Kind, form: Enroll, request: Request):
    require(form.consent and form.adult, "Adult opt-in is required.")
    with access(request,("student",)) as (db,p):
        require_enabled(db,kind)
        pid = p["id"]
    with inference():
        if kind=="face":
            vecs = [vision.single(vision.decode(s))["vector"] for s in form.samples]
        else:
            vecs = [audio.embed(s) for s in form.samples]
        require(len({hashlib.sha256(v.tobytes()).digest() for v in vecs}) == 3,
                "Use three different captures.",422)
    with access(request,("student",),True) as (db,p):
        org,module = require_enabled(db,kind)
        require(p["id"]==pid)
        config = vision.policy(module.VERSION)
        require(config, "Enrollment requires reviewed calibration.",409)
        own = vision.unit(vecs)
        require((own@own.T).min() >= config["threshold"], "Samples differ. Retake them.",422)
        refs = references(db,kind,module.VERSION,approved=False)
        refs.pop(pid,None)
        if refs:
            require(float(vision.scores(own,refs).max()) < config["threshold"],
                    "Enrollment needs identity review. Contact the administrator.",409)
        revoke(db,pid,kind)
        cid = uid()
        db.execute("INSERT INTO consent VALUES(?,?,?,?,NULL,?,?)",
                  (cid,pid,kind,now(),now()+org["retention"]*86400,"adult-voluntary-v1"))
        key = vault(db.org,kind+":"+pid+":"+module.VERSION)
        blob = key.encrypt(json.dumps(own.tolist()).encode()).decode()
        db.execute("INSERT INTO templates VALUES(?,?,?,?,?,0)",(pid,kind,cid,module.VERSION,blob))
        db.log(pid,"Submitted "+kind+" enrollment",cid)
    return {"pending":True}


@router.post("/biometrics/{kind}/revoke")
def withdraw(kind: Kind, request: Request):
    with access(request,("student",),True) as (db,p):
        revoke(db,p["id"],kind)
    return {"removed":True}


@router.post("/biometrics/{kind}/approve/{pid}")
def approve(kind: Kind, pid: str, request: Request):
    with access(request,ADMINS,True) as (db,p):
        require_enabled(db,kind)
        row = db.execute("UPDATE templates SET approved=1 WHERE person=? AND kind=? AND approved=0",(pid,kind))
        require(row.rowcount, "No pending enrollment.",404)
        db.log(p["id"],"Approved "+kind+" enrollment",pid)
    return {"approved":True}


class Photo(Form):
    image: Payload
    all_consented: bool


@router.post("/photos/{lid}")
def photo(lid: str, form: Photo, request: Request):
    require(form.all_consented,"Only use photographs of consenting adults.")
    with access(request,MANAGERS) as (db,p):
        row = lecture(db,p,lid,True)
        live(row)
        require_enabled(db,"face")
        refs = references(db,"face",vision.VERSION,lid)
        consent_ids = db.rows("SELECT person,consent_id FROM templates WHERE kind='face' ORDER BY person")
    start = perf_counter()
    with inference():
        result,times = vision.analyze(vision.decode(form.image),refs,vision.policy())
    duration = round((perf_counter()-start)*1000)
    with access(request,MANAGERS,True) as (db,p):
        live(lecture(db,p,lid,True))
        require_enabled(db,"face")
        require(consent_ids==db.rows("SELECT person,consent_id FROM templates WHERE kind='face' ORDER BY person")
                and refs.keys()==references(db,"face",vision.VERSION,lid).keys(),
                "Consent or roster changed. Discard this result and retry.",409)
        counts = Counter(item["category"] for item in result)
        for category,quantity in (counts or {"no faces":1}).items():
            db.execute("INSERT INTO recognition VALUES(?,?,?,?,?,?,?)",
                       (uid(),lid,vision.VERSION,category,quantity,duration,now()))
        db.log(p["id"],"Photo reviewed by model",lid,counts=dict(counts))
    return dict(faces=result, timing=times, elapsed=duration)


def bound_challenge(request, key):
    return digest("motion:"+cookie(request)[1]+":"+key)


@router.post("/challenge/{lid}")
def create_challenge(lid: str, request: Request):
    with access(request,("student",),True) as (db,p):
        row = lecture(db,p,lid)
        live(row)
        require(row["method"]=="review")
        require_enabled(db,"face")
        require(references(db,"face",vision.VERSION,lid,p["id"]), "No approved profile.",409)
        key, action = uid(),secrets.choice(["left","right"])
        db.execute("DELETE FROM challenges WHERE person=?",(p["id"],))
        db.execute("INSERT INTO challenges VALUES(?,?,?,?,?)",(bound_challenge(request,key),p["id"],lid,action,now()+90))
    return {"id":key,"action":action}


class Proof(Form):
    id: str
    frames: list[Payload] = Field(min_length=3,max_length=3)
    voice: Payload = ""


@router.post("/challenge/{lid}/verify")
def verify(lid: str, form: Proof, request: Request):
    with access(request,("student",),True) as (db,p):
        live(lecture(db,p,lid))
        require_enabled(db,"face")
        require(references(db,"face",vision.VERSION,lid,p["id"]), "No approved profile.",409)
        if form.voice:
            require_enabled(db, "voice")
            require(references(db,"voice",audio.VERSION,lid,p["id"]), "No approved voice profile.",409)
        key = bound_challenge(request,form.id)
        challenge = db.one("SELECT * FROM challenges WHERE id=? AND lecture=? AND person=? AND expires>?",
                           (key,lid,p["id"],now()),required=True)
        db.execute("DELETE FROM challenges WHERE id=?",(key,))
    with inference():
        frames = [vision.single(vision.decode(x)) for x in form.frames]
        voice_vec = audio.embed(form.voice) if form.voice and audio.available() else None
    with access(request,("student",),True) as (db,p):
        row = lecture(db,p,lid)
        require(challenge["expires"]>now() and p["id"]==challenge["person"])
        require_enabled(db,"face")
        refs = references(db,"face",vision.VERSION,lid,p["id"])
        config = vision.policy()
        require(refs and config)
        vs = np.asarray([f["vector"] for f in frames])
        pose = [f["yaw"] for f in frames]
        sign = 1 if challenge["action"]=="left" else -1
        consistent = (vision.scores(vs,refs).min()>=config["threshold"] and
                      (vision.unit(vs)@vision.unit(vs).T).min()>=config["threshold"] and
                      abs(pose[0])<.13 and abs(pose[2])<.13 and sign*pose[1]>.18 and
                      len({v.tobytes() for v in vs})==3)
        source = "face-review"
        if form.voice:
            require_enabled(db,"voice")
            voice_refs = references(db,"voice",audio.VERSION,lid,p["id"])
            vp = vision.policy(audio.VERSION)
            require(voice_vec is not None and voice_refs and vp)
            consistent = consistent and vision.scores([voice_vec],voice_refs)[0,0]>=vp["threshold"]
            source = "face-voice-review"
        return student_checkin(db,p,row,source,"Pending verification" if consistent else "Requires review")
