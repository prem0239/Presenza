"""One process, temporary synthetic workspaces, no registration, mail, upload or model access."""
import secrets
from threading import RLock
from typing import Literal

from fastapi import APIRouter, Request, Response

from . import attendance, core, demo, identity, reports, school
from .core import database, digest, now, require
from .identity import COOKIE, Form, access

if not core.PREVIEW:
    raise RuntimeError("Preview routes are available only in preview mode.")

router = APIRouter()
# Register only explicitly selected operations. New routes are private by default.
allowed = {
    "GET": {"me", "classes", "classes/{cid}/members", "lectures", "lectures/{lid}/roll",
            "lectures/{lid}/qr", "requests", "stats", "export/{fmt}", "admin"},
    "POST": {"read", "join", "classes", "classes/{cid}/members/{student}", "classes/{cid}/rotate",
             "classes/{cid}/announce", "lectures", "lectures/{lid}/roll", "lectures/{lid}/close",
             "lectures/{lid}/checkin", "requests", "requests/{rid}", "catalog", "catalog/{item}/remove"}
}
for module in (school, attendance, reports):
    for route in module.router.routes:
        if route.methods and all(route.path.removeprefix("/api/") in allowed.get(m, set())
                                 for m in route.methods):
            router.routes.append(route)

TTL = 3600
CAPACITY = 100
lock = RLock()
expires = {}


def active(org):
    with lock:
        return expires.get(org, 0) > now()


def discard(org):
    # Only server-created keys enter the registry. No client-supplied file paths.
    if org not in expires:
        return
    expires[org] = 0
    try:
        for suffix in ("", "-wal", "-shm"):
            (core.DATA / f"org-{org}.sqlite3{suffix}").unlink(missing_ok=True)
    except PermissionError:  # Windows may still be closing an open read transaction.
        return
    del expires[org]


class Choice(Form):
    role: Literal["teacher", "student", "admin"]


@router.post("/api/demo/start")
def start(form: Choice, request: Request, response: Response):
    with lock:
        for org, end in list(expires.items()):
            if end <= now():
                discard(org)
        if request.cookies.get(COOKIE, "").partition(".")[0] in expires:
            with access(request) as (db, _):
                org = db.org
        else:
            require(len(expires) < CAPACITY, "Demo is busy. Please try again later.", 503)
            org = "demo-" + secrets.token_hex(12)
            expires[org] = now() + TTL
            try:
                demo.seed(org)
            except Exception:
                discard(org)
                raise
        with database(org, write=True) as db:
            person = db.one("SELECT id FROM people WHERE email=? AND role=?",
                            (form.role+"@example.org", form.role), required=True)["id"]
            token = secrets.token_urlsafe(32)
            db.execute("DELETE FROM credentials")
            db.execute("INSERT INTO credentials VALUES(?,?,?,?,?,?)",
                       (digest(token), person, "session", expires[org], now(), "College demo"))
            db.log(person, "Opened demo view", person, role=form.role)
        response.set_cookie(COOKIE, f"{org}.{token}", httponly=True, samesite="strict",
                            secure=not core.LOCAL, max_age=expires[org]-now(), path="/")
        return {"role": form.role, "expires": expires[org]}


@router.post("/api/logout")
def finish(request: Request, response: Response):
    with lock:
        with access(request) as (db, _):
            org = db.org
        discard(org)
    response.delete_cookie(COOKIE, secure=not core.LOCAL, httponly=True, samesite="strict")
    return {"signed_in": False}


@router.get("/api/demo/lab")
def lab(request: Request, threshold: int = 75, margin: int = 8):
    """Exercise the real assignment solver using transparent, fabricated cosine scores."""
    from ai_engine.vision import assign
    require(1 <= threshold <= 100 and 1 <= margin <= 100, "Use values from 1 to 100.", 422)
    with access(request):
        names = ["Learner 01", "Learner 02", "Learner 03"]
        matrix = [[.94, .12, .28], [.83, .11, .05], [.09, .84, .81],
                  [.14, .17, .89], [.21, .46, .28]]
        results = assign(matrix, names, {"threshold": threshold/100, "margin": margin/100})
        return {"names": names, "rows": [dict(scores=row, **item) for row, item in zip(matrix, results)]}
