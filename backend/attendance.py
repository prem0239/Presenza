"""Transactional lecture roster. A missing decision has no attendance effect."""
import hmac
import io
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request, Response
from pydantic import Field
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
from PIL import Image, ImageDraw

from .core import digest, now, require, uid
from .identity import MANAGERS, STAFF, Form, access, clean
from .school import course, visible

router = APIRouter(prefix="/api")
Status = Literal["Present", "Absent", "Late", "Excused", "On leave", "Pending verification", "Requires review"]


def lecture(db, p, lid, manage=False):
    row = db.one("SELECT * FROM lectures WHERE id=?", (lid,), required=True)
    course(db, p, row["class_id"], manage)
    if p["role"] == "student":
        require(db.one("SELECT 1 FROM roll WHERE lecture=? AND student=?", (lid, p["id"])))
    return row


def live(row):
    require(not row["closed"] and row["starts"] <= now() < row["ends"],
            "The check-in window is closed.", 409)


class Lecture(Form):
    class_id: str
    title: str
    starts: int = Field(ge=0, le=4102444800, default=0)
    minutes: int = Field(ge=1, le=480)
    method: Literal["manual", "review", "qr"]
    request_id: str = Field(min_length=12, max_length=80)


@router.post("/lectures")
def schedule(form: Lecture, request: Request):
    with access(request, MANAGERS, True) as (db, p):
        c = course(db, p, form.class_id, True)
        prev = db.one("SELECT * FROM lectures WHERE created_by=? AND request_id=?", (p["id"], form.request_id))
        if prev:
            require(prev["class_id"] == c["id"] and prev["title"] == clean(form.title)
                    and prev["method"] == form.method and (not form.starts or form.starts == prev["starts"])
                    and prev["ends"]-prev["starts"] == form.minutes*60, "Request ID was already used.", 409)
            return prev
        start = form.starts or now()
        end = start + form.minutes * 60
        require(start >= now()-60, "Select a future time.", 422)
        zone = ZoneInfo(db.one("SELECT zone FROM institution")["zone"])
        day = datetime.fromtimestamp(start, zone).date().isoformat()
        require(not db.one("SELECT 1 FROM catalog WHERE kind='holiday' AND name=?", (day,)),
                "A holiday is scheduled on that day.", 409)
        require(not db.one("""SELECT 1 FROM lectures WHERE class_id=? AND closed IS NULL
                        AND starts<? AND ends>?""", (c["id"], end, start)), "Class already has a session then.", 409)
        lid = uid()
        db.execute("INSERT INTO lectures VALUES (?,?,?,?,?,NULL,?,?,?)",
                   (lid, c["id"], clean(form.title), start, end, form.method, p["id"], form.request_id))
        db.execute("""INSERT INTO roll SELECT ?,e.student FROM enrollment e JOIN people u ON u.id=e.student
                      WHERE e.class_id=? AND e.status='approved' AND u.active=1""", (lid, c["id"]))
        db.log(p["id"], "Scheduled lecture", lid, method=form.method)
        return lecture(db, p, lid)


@router.get("/lectures")
def list_lectures(request: Request, page: int = 0):
    with access(request) as (db, p):
        scope, args = visible(p)
        if p["role"] == "student":
            return db.rows(f"""SELECT l.*,c.name,c.subject,m.status,m.revision FROM lectures l
                JOIN classes c ON c.id=l.class_id JOIN roll r ON r.lecture=l.id
                LEFT JOIN marks m ON m.lecture=r.lecture AND m.student=r.student
                WHERE {scope} AND r.student=? ORDER BY l.starts DESC LIMIT 100 OFFSET ?""",
                (*args, p["id"], max(0, page)*100))
        return db.rows(f"""SELECT l.*,c.name,c.subject,
            (SELECT count(*) FROM roll r WHERE r.lecture=l.id) AS size,
            (SELECT count(*) FROM marks m WHERE m.lecture=l.id AND m.status IN ('Present','Late')) AS attended,
            (SELECT count(*) FROM marks m WHERE m.lecture=l.id AND m.status IN
                ('Pending verification','Requires review')) AS pending
            FROM lectures l JOIN classes c ON c.id=l.class_id WHERE {scope}
            ORDER BY l.starts DESC LIMIT 100 OFFSET ?""", (*args, max(0, page)*100))


@router.get("/lectures/{lid}/roll")
def roster(lid: str, request: Request):
    with access(request, STAFF) as (db, p):
        row = lecture(db, p, lid)
        people = db.rows("""SELECT r.student,u.name,u.email,m.status,m.method,COALESCE(m.revision,0) AS revision
                        FROM roll r JOIN people u ON u.id=r.student LEFT JOIN marks m
                        ON m.lecture=r.lecture AND m.student=r.student WHERE r.lecture=? ORDER BY u.name""", (lid,))
        return {"lecture": row, "people": people}


def qr_value(db, lid, interval):
    return f"{int(digest(f'qr:{db.org}:{lid}:{interval}')[:16],16) % 10**8:08d}"


def qr_png(text):
    qr = QRCode(None, QRErrorCorrectLevel.M)
    qr.addData(text)
    qr.make()
    n = qr.getModuleCount()
    img = Image.new("1", ((n+8)*8, (n+8)*8), 1)
    draw = ImageDraw.Draw(img)
    for y in range(n):
        for x in range(n):
            if qr.isDark(y, x):
                a, b = (x+4)*8, (y+4)*8
                draw.rectangle((a,b,a+7,b+7), fill=0)
    data = io.BytesIO()
    img.save(data, "PNG")
    return data.getvalue()


@router.get("/lectures/{lid}/qr")
def get_qr(lid: str, request: Request):
    import base64
    with access(request, MANAGERS) as (db, p):
        row = lecture(db, p, lid, True)
        live(row)
        require(row["method"] == "qr")
        tick = now()//30
        value = qr_value(db, lid, tick)
        return {"code": value, "image": base64.b64encode(qr_png(value)).decode(), "expires": (tick+1)*30}


class Checkin(Form):
    code: str = ""


def student_checkin(db, p, row, method, status):
    live(row)
    lid, pid = row["id"], p["id"]
    cur = db.execute("""INSERT INTO marks VALUES (?,?,?,?,?,?,1) ON CONFLICT(lecture,student)
                        DO NOTHING""", (lid, pid, status, method, pid, now()))
    db.log(pid, "Student check-in" if cur.rowcount else "Repeated check-in", lid, method=method)
    return db.one("SELECT status,revision FROM marks WHERE lecture=? AND student=?", (lid,pid))


@router.post("/lectures/{lid}/checkin")
def checkin(lid: str, form: Checkin, request: Request):
    with access(request, ("student",), True) as (db, p):
        row = lecture(db, p, lid)
        live(row)
        require(row["method"] in ("qr", "review"), "This is a teacher-controlled session.")
        if row["method"] == "qr":
            require(form.code.isascii() and hmac.compare_digest(form.code, qr_value(db,lid,now()//30)),
                    "Code incorrect or expired. Scan the current one.")
            return student_checkin(db, p, row, "qr", "Present")
        return student_checkin(db, p, row, "self", "Pending verification")


class Mark(Form):
    student: str
    source: Literal["manual","photo"] | None = None
    status: Status
    revision: int = Field(ge=0)


class Batch(Form):
    marks: list[Mark] = Field(min_length=1, max_length=500)
    reason: str = ""
    source: Literal["manual","photo"] = "manual"
    confirmed: bool


def write_mark(db, p, row, mark, source, reason):
    lid = row["id"]
    require(db.one("SELECT 1 FROM roll WHERE lecture=? AND student=?", (lid,mark.student)),
            "Student is outside this roster.", 409)
    previous = db.one("SELECT * FROM marks WHERE lecture=? AND student=?", (lid,mark.student))
    if previous and previous["status"] == mark.status:
        return
    require((previous["revision"] if previous else 0) == mark.revision,
            "The roll changed. Refresh before saving.", 409)
    if row["closed"] or (previous and previous["status"] not in ("Pending verification","Requires review")):
        require(len(reason.strip()) >= 4, "Give a reason for the correction.", 422)
    db.execute("""INSERT INTO marks VALUES(?,?,?,?,?,?,?) ON CONFLICT(lecture,student)
        DO UPDATE SET status=excluded.status,method=excluded.method,actor=excluded.actor,
        changed=excluded.changed,revision=excluded.revision""",
        (lid,mark.student,mark.status,source,p["id"],now(),mark.revision+1))
    db.log(p["id"], "Attendance decision", lid, student=mark.student, source=source,
           before=previous["status"] if previous else None, after=mark.status, reason=reason)
    db.notify(mark.student, f"{row['title']} · {mark.status}")


@router.post("/lectures/{lid}/roll")
def record(lid: str, form: Batch, request: Request):
    require(form.confirmed, "Confirm the reviewed roster.", 422)
    require(len({m.student for m in form.marks}) == len(form.marks), "Duplicate student.", 422)
    with access(request, MANAGERS, True) as (db, p):
        row = lecture(db, p, lid, True)
        require(row["starts"] <= now(), "Lecture has not started.", 409)
        for mark in form.marks:
            write_mark(db, p, row, mark, mark.source or form.source, form.reason)
    return {"saved": True}


@router.post("/lectures/{lid}/close")
def close(lid: str, request: Request):
    with access(request, MANAGERS, True) as (db, p):
        row = lecture(db, p, lid, True)
        if not row["closed"]:
            db.execute("UPDATE lectures SET closed=? WHERE id=?", (now(), lid))
            db.log(p["id"], "Closed lecture", lid)
    return {"closed": True}


class Petition(Form):
    lecture: str
    kind: Literal["leave","correction"]
    reason: str


@router.post("/requests")
def submit(form: Petition, request: Request):
    with access(request, ("student",), True) as (db,p):
        row = lecture(db,p,form.lecture)
        require(form.kind == "leave" or row["starts"] <= now(), "Lecture has not started.", 409)
        rid = uid()
        db.execute("""INSERT INTO requests(id,lecture,student,kind,reason,created)
                      VALUES (?,?,?,?,?,?)""", (rid,row["id"],p["id"],form.kind,clean(form.reason,256),now()))
        db.notify(course(db,p,row["class_id"])["teacher"], f"New {form.kind} request · {row['title']}")
        db.log(p["id"], "Submitted "+form.kind, rid)
    return {"id": rid}


@router.get("/requests")
def petitions(request: Request):
    with access(request) as (db,p):
        condition, args = visible(p)
        if p["role"] == "student":
            condition += " AND r.student=?"
            args.append(p["id"])
        return db.rows(f"""SELECT r.*,l.title,l.starts,c.name AS class_name,p.name,
                     COALESCE(m.revision,0) AS revision,m.status FROM requests r
                     JOIN lectures l ON r.lecture=l.id JOIN classes c ON l.class_id=c.id
                     JOIN people p ON p.id=r.student LEFT JOIN marks m ON m.lecture=l.id AND m.student=r.student
                     WHERE {condition} ORDER BY CASE WHEN r.state='pending' THEN 0 ELSE 1 END,
                     r.created DESC LIMIT 200""", args)


class Decision(Form):
    approve: bool
    status: Status = "Present"
    revision: int = 0
    reason: str


@router.post("/requests/{rid}")
def decide(rid: str, form: Decision, request: Request):
    reason = clean(form.reason, 256)
    with access(request, MANAGERS, True) as (db,p):
        item = db.one("SELECT * FROM requests WHERE id=? AND state='pending'", (rid,), required=True)
        row = lecture(db,p,item["lecture"],True)
        state = "approved" if form.approve else "declined"
        if form.approve:
            status = "On leave" if item["kind"] == "leave" else form.status
            require(status not in ("Pending verification","Requires review"), "Choose a final status.", 422)
            write_mark(db,p,row,Mark(student=item["student"],status=status,revision=form.revision),
                       "request",reason)
        db.execute("UPDATE requests SET state=? WHERE id=?", (state,rid))
        db.notify(item["student"], f"{row['title']} · Request {state}. {reason}")
        db.log(p["id"], "Request "+state, rid, reason=reason)
    return {"state": state}
