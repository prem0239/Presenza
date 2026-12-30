"""Organization administration, enrollment and class-scoped queries."""
import csv
import io
import json
import secrets
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Request
from pydantic import Field

from . import core
from .core import now, require, uid
from .identity import (ADMINS, MANAGERS, PUBLIC, STAFF, Form, access, clean, email, issue,
                       provision)

router = APIRouter(prefix="/api")


def course(db, p, cid, manage=False):
    c = db.one("SELECT * FROM classes WHERE id=?", (cid,), required=True)
    if p["role"] == "student":
        require(not manage and db.one("""SELECT 1 FROM enrollment WHERE class_id=? AND student=?
                          AND status='approved'""", (cid, p["id"])))
    elif p["role"] == "teacher":
        require(c["teacher"] == p["id"])
    elif manage:
        require(p["role"] in ADMINS)
    else:
        require(p["role"] in STAFF)
    return c


def visible(p, alias="c"):
    if p["role"] == "student":
        return (f"{alias}.id IN (SELECT class_id FROM enrollment WHERE student=? AND status='approved')",
                [p["id"]])
    if p["role"] == "teacher":
        return f"{alias}.teacher=?", [p["id"]]
    require(p["role"] in STAFF)
    return "1=1", []


@router.get("/me")
def me(request: Request):
    with access(request) as (db, p):
        org = db.one("SELECT * FROM institution", required=True)
        person = {k: p[k] for k in PUBLIC.split(",")}
        sessions = db.rows("""SELECT device,created,expires FROM credentials WHERE person=?
               AND purpose='session' AND expires>? ORDER BY created DESC""", (p["id"], now()))
        history = db.rows("""SELECT created,event FROM audit WHERE actor=? AND event IN
                 ('Signed in','Sign-in failed','Signed out') ORDER BY created DESC LIMIT 10""", (p["id"],))
        consent = db.rows("""SELECT c.kind,c.expires,t.approved FROM consent c JOIN templates t
                   ON t.consent_id=c.id WHERE c.person=? AND c.revoked IS NULL AND c.expires>?""",
                          (p["id"], now()))
        notifications = db.rows("""SELECT id,body,created,seen FROM notifications WHERE person=?
                                ORDER BY created DESC LIMIT 60""", (p["id"],))
        from ai_engine import vision
        from ai_engine import audio
        return dict(user=person, org=org, sessions=sessions, logins=history, mfa=bool(p["mfa"]),
                    notices=notifications, consent=consent,
                    passkeys=db.rows("SELECT id,name,created,last_used FROM passkeys WHERE person=? ORDER BY created",
                                     (p["id"],)),
                    voice=bool(org["biometrics"] and audio.available() and vision.policy(audio.VERSION)),
                    vision=bool(org["biometrics"] and vision.available()),
                    face_enroll=bool(org["biometrics"] and vision.available() and vision.policy()))


@router.post("/read")
def read(request: Request):
    with access(request, write=True) as (db, p):
        db.execute("UPDATE notifications SET seen=1 WHERE person=?", (p["id"],))
    return {"saved": True}


class Institution(Form):
    org: str
    name: str
    admin_name: str
    admin_email: str


@router.post("/institutions")
def institutions(form: Institution, request: Request):
    require(core.LOCAL and not core.PG, "Provision hosted institutions with the operator CLI.")
    with access(request, ("superadmin",), True) as (db, p):
        require(form.org != db.org, "Choose a new institution code.", 409)
        provision(form.org, form.name, form.admin_email, form.admin_name)
        db.log(p["id"], "Provisioned institution", form.org)
    return {"created": True}


class Policy(Form):
    name: str
    target: int = Field(ge=1, le=100)
    zone: str
    retention: int = Field(ge=1, le=365)
    biometrics: bool = False


@router.post("/policy")
def policy(form: Policy, request: Request):
    try:
        ZoneInfo(form.zone)
    except (ValueError, ZoneInfoNotFoundError):
        raise core.HTTPException(422, "Use an IANA timezone such as Asia/Kolkata.")
    with access(request, ADMINS, True) as (db, p):
        db.execute("UPDATE institution SET name=?,target=?,zone=?,retention=?,biometrics=?",
                   (clean(form.name), form.target, form.zone, form.retention, int(form.biometrics)))
        if not form.biometrics:
            db.execute("DELETE FROM templates")
            db.execute("UPDATE consent SET revoked=? WHERE revoked IS NULL", (now(),))
        else:
            db.execute("UPDATE consent SET expires=? WHERE expires>? AND revoked IS NULL",
                       (now()+form.retention*86400, now()+form.retention*86400))
        db.log(p["id"], "Updated policy", db.org, target=form.target, biometrics=form.biometrics)
    return {"saved": True}


class Invite(Form):
    name: str
    email: str
    role: str = Field(pattern="^(head|teacher|student|admin)$")


@router.post("/people")
def invite(form: Invite, request: Request):
    with access(request, ADMINS, True) as (db, p):
        require(form.role != "admin" or p["role"] == "superadmin")
        pid, addr = uid(), email(form.email)
        db.execute("INSERT INTO people(id,email,name,role,created) VALUES(?,?,?,?,?)",
                   (pid, addr, clean(form.name), form.role, now()))
        issue(db, pid, addr)
        db.log(p["id"], "Invited "+form.role, pid)
    return {"id": pid}


class Import(Form):
    content: str = Field(max_length=200000)


@router.post("/import")
def import_students(form: Import, request: Request):
    with access(request, ADMINS, True) as (db, p):
        reader = csv.DictReader(io.StringIO(form.content.lstrip("\ufeff")))
        require(reader.fieldnames == ["name", "email"], "Use the header name,email.", 422)
        rows = list(reader)
        require(0 < len(rows) <= 500, "Upload 1–500 students.", 422)
        for r in rows:
            require(r.get("name") and r.get("email") and None not in r, "Invalid CSV row.", 422)
            db.execute("INSERT INTO people(id,email,name,role,created) VALUES(?,?,?,'student',?)",
                       (uid(), email(r["email"]), clean(r["name"]), now()))
        db.log(p["id"], "Imported students", db.org, count=len(rows))
    return {"count": len(rows)}


class PersonUpdate(Form):
    active: bool
    role: str = Field(pattern="^(head|teacher|student)$")


@router.post("/people/{person}")
def update_person(person: str, form: PersonUpdate, request: Request):
    with access(request, ADMINS, True) as (db, p):
        row = db.one("SELECT role FROM people WHERE id=?", (person,), required=True)
        require(row["role"] not in ADMINS and p["id"] != person)
        if row["role"] != form.role:
            require(not db.one("SELECT 1 FROM classes WHERE teacher=?", (person,)) and
                    not db.one("SELECT 1 FROM enrollment WHERE student=?", (person,)),
                    "An account with academic history cannot change role.", 409)
        db.execute("UPDATE people SET active=?,role=? WHERE id=?", (int(form.active), form.role, person))
        db.execute("DELETE FROM credentials WHERE person=?", (person,))
        if not form.active or row["role"] != form.role:
            db.execute("DELETE FROM passkeys WHERE person=?", (person,))
            db.execute("DELETE FROM templates WHERE person=?", (person,))
            db.execute("UPDATE consent SET revoked=? WHERE person=? AND revoked IS NULL", (now(), person))
        db.log(p["id"], "Account updated", person, active=form.active, role=form.role)
    return {"saved": True}


@router.get("/admin")
def admin(request: Request, q: str = "", page: int = 0):
    with access(request, ADMINS) as (db, p):
        term = "%" + q[:80].lower() + "%"
        clause, args = (" WHERE lower(name) LIKE ? OR email LIKE ?", [term,term]) if q else ("", [])
        people = db.rows(f"SELECT {PUBLIC} FROM people"+clause+" ORDER BY name,id LIMIT 51 OFFSET ?",
                         (*args,max(0,min(page,100000))*50))
        audit = db.rows("""SELECT a.*,p.name FROM audit a LEFT JOIN people p ON p.id=a.actor
                        ORDER BY a.created DESC LIMIT 100""")
        for r in audit:
            r["details"] = json.loads(r["details"])
        stats = db.rows("SELECT role, count(*) AS n FROM people GROUP BY role")
        recognition = db.rows("SELECT category,SUM(quantity) AS n FROM recognition GROUP BY category")
        storage = None if core.PG else (core.DATA / f"org-{db.org}.sqlite3").stat().st_size
        pending = db.rows("""SELECT t.person,t.kind,p.name FROM templates t JOIN people p ON p.id=t.person
                JOIN consent c ON c.id=t.consent_id WHERE t.approved=0 AND c.expires>? AND c.revoked IS NULL""",
                          (now(),))
        return dict(people=people[:50], more=len(people)>50, audit=audit, stats=stats,
                    recognition=recognition, storage=storage, pending=pending,
                    can_provision=core.LOCAL and not core.PG and p["role"] == "superadmin")


class Catalog(Form):
    kind: str = Field(pattern="^(department|course|semester|year|room|subject|holiday)$")
    name: str


@router.post("/catalog")
def catalog(form: Catalog, request: Request):
    with access(request, ADMINS, True) as (db, p):
        name = clean(form.name)
        if form.kind == "holiday":
            try:
                name = date.fromisoformat(name).isoformat()
            except ValueError:
                raise core.HTTPException(422, "Enter a valid holiday date.")
        db.execute("INSERT INTO catalog VALUES(?,?,?)", (uid(), form.kind, name))
        db.log(p["id"], "Added "+form.kind, name)
    return {"saved": True}


@router.post("/catalog/{item}/remove")
def remove_catalog(item: str, request: Request):
    with access(request, ADMINS, True) as (db, p):
        db.execute("DELETE FROM catalog WHERE id=?", (item,))
        db.log(p["id"], "Removed catalog entry", item)
    return {"saved": True}


class Course(Form):
    name: str
    subject: str
    teacher: str = ""
    department: str = ""
    course: str = ""
    semester: str = ""
    year: str = ""
    room: str = ""


@router.post("/classes")
def create_class(form: Course, request: Request):
    with access(request, MANAGERS, True) as (db, p):
        teacher = form.teacher or p["id"]
        if teacher != p["id"]:
            require(p["role"] in ADMINS and db.one("""SELECT 1 FROM people WHERE id=?
                    AND role='teacher' AND active=1 AND verified=1""", (teacher,)))
        values = []
        for kind in ("department", "course", "semester", "year", "room"):
            value = getattr(form, kind)
            require(not value or db.one("SELECT 1 FROM catalog WHERE id=? AND kind=?", (value, kind)))
            values.append(value or None)
        cid, code = uid(), secrets.token_hex(5).upper()
        db.execute("""INSERT INTO classes(id,name,subject,code,teacher,created,department,course,
                    semester,year,room) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                   (cid, clean(form.name), clean(form.subject), code, teacher, now(), *values))
        db.log(p["id"], "Created class", cid)
    return {"id": cid, "code": code}


@router.get("/classes")
def classes(request: Request):
    with access(request) as (db, p):
        condition, args = visible(p)
        select = """SELECT c.*,p.name AS teacher_name,(SELECT count(*) FROM enrollment e
                     WHERE e.class_id=c.id AND e.status='approved') AS size"""
        joins = " FROM classes c JOIN people p ON p.id=c.teacher "
        if p["role"] == "student":
            select = "SELECT c.id,c.name,c.subject,p.name AS teacher_name,e.status"
            joins += " JOIN enrollment e ON c.id=e.class_id "
            condition, args = "e.student=?", [p["id"]]
        rows = db.rows(select+joins+"WHERE c.archived=0 AND "+condition+" ORDER BY c.name", args)
        catalog = db.rows("SELECT * FROM catalog ORDER BY name") if p["role"] in STAFF else []
        teachers = db.rows("""SELECT id,name FROM people WHERE active=1 AND verified=1
                              AND role='teacher' ORDER BY name""") if p["role"] in ADMINS else []
        return dict(classes=rows, catalog=catalog, teachers=teachers)


@router.post("/classes/{cid}/rotate")
def rotate(cid: str, request: Request):
    with access(request, MANAGERS, True) as (db, p):
        course(db, p, cid, True)
        code = secrets.token_hex(5).upper()
        db.execute("UPDATE classes SET code=? WHERE id=?", (code, cid))
        db.log(p["id"], "Replaced class code", cid)
    return {"code": code}


class Join(Form):
    code: str


@router.post("/join")
def join(form: Join, request: Request):
    with access(request, ("student",), True) as (db, p):
        c = db.one("SELECT * FROM classes WHERE code=? AND archived=0", (form.code.strip().upper(),))
        require(c, "No class found for that code.", 404)
        r = db.execute("""INSERT INTO enrollment VALUES(?,?,'pending') ON CONFLICT(class_id,student)
                  DO UPDATE SET status='pending' WHERE enrollment.status='declined'""", (c["id"], p["id"]))
        if r.rowcount:
            db.notify(c["teacher"], f"{p['name']} requested to join {c['name']}.")
            db.log(p["id"], "Requested membership", c["id"])
    return {"requested": True}


@router.get("/classes/{cid}/members")
def members(cid: str, request: Request):
    with access(request, STAFF) as (db, p):
        course(db, p, cid)
        return db.rows("""SELECT p.id,p.name,p.email,e.status,p.active FROM enrollment e JOIN people p
                        ON p.id=e.student WHERE e.class_id=? ORDER BY p.name""", (cid,))


class Approval(Form):
    approved: bool


@router.post("/classes/{cid}/members/{student}")
def approve(cid: str, student: str, form: Approval, request: Request):
    with access(request, MANAGERS, True) as (db, p):
        c = course(db, p, cid, True)
        status = "approved" if form.approved else "declined"
        row = db.execute("UPDATE enrollment SET status=? WHERE class_id=? AND student=?", (status,cid,student))
        require(row.rowcount, "No membership found.", 404)
        if form.approved:
            db.execute("""INSERT INTO roll SELECT id,? FROM lectures WHERE class_id=? AND starts>?
                       AND closed IS NULL ON CONFLICT DO NOTHING""", (student,cid,now()))
        else:
            db.execute("""DELETE FROM roll WHERE student=? AND lecture IN
                       (SELECT id FROM lectures WHERE class_id=? AND starts>?)
                       AND NOT EXISTS(SELECT 1 FROM requests r WHERE r.student=roll.student AND r.lecture=roll.lecture)
                       AND NOT EXISTS(SELECT 1 FROM marks m WHERE m.student=roll.student AND m.lecture=roll.lecture)""",
                       (student,cid,now()))
        db.notify(student, f"Membership {status} for {c['name']}.")
        db.log(p["id"], "Membership "+status, cid, student=student)
    return {"status": status}


class Announcement(Form):
    text: str


@router.post("/classes/{cid}/announce")
def announce(cid: str, form: Announcement, request: Request):
    with access(request, MANAGERS, True) as (db, p):
        c = course(db, p, cid, True)
        for r in db.rows("SELECT student FROM enrollment WHERE class_id=? AND status='approved'", (cid,)):
            db.notify(r["student"], c["name"]+" · "+clean(form.text, 240))
        db.log(p["id"], "Class announcement", cid)
    return {"sent": True}
