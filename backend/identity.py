"""Sign-in, one-use email codes, roles and revocable browser sessions."""
import base64
import hmac
import os
import re
import secrets
import smtplib
import ssl
import struct
from contextlib import contextmanager
from email.message import EmailMessage
from urllib.parse import quote

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from . import core
from .core import database, digest, now, require, uid, vault

router = APIRouter(prefix="/api")
ADMINS = ("admin", "superadmin")
MANAGERS = (*ADMINS, "teacher")
STAFF = (*MANAGERS, "head")
COOKIE = "presenza" if core.LOCAL else "__Host-presenza"
PUBLIC = "id,name,email,role,verified,active"
HOURS = 8


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=256)


class Account(Form):
    org: str
    email: str


class Login(Account):
    password: str
    otp: str = ""


class Activation(Account):
    code: str
    password: str
    name: str = ""


def clean(s, maximum=90):
    s = " ".join(s.split())
    require(0 < len(s) <= maximum, f"Enter between 1 and {maximum} characters.", 422)
    return s


def email(s):
    s = s.strip().lower()
    require(len(s) <= 254 and re.fullmatch(r"[a-z0-9._+%-]+@[a-z0-9.-]+\.[a-z]{2,}", s),
            "Enter a valid email address.", 422)
    return s


def password_hash(value):
    require(15 <= len(value) <= 256 and value.strip(), "Use at least 15 characters.", 422)
    kdf = Argon2id(salt=os.urandom(16), length=32, iterations=3, lanes=1, memory_cost=32768)
    return kdf.derive_phc_encoded(value.encode())


def password_ok(value, encoded):
    try:
        Argon2id.verify_phc_encoded(value.encode(), encoded)
        return True
    except InvalidKey:
        return False


def totp(secret, tick):
    key = base64.b32decode(secret)
    mac = hmac.digest(key, struct.pack(">Q", tick), "sha1")
    offset = mac[-1] & 15
    number = int.from_bytes(mac[offset:offset+4], "big") & 0x7fffffff
    return f"{number % 1000000:06d}"


def match_tick(secret, otp, last=0):
    tick = now() // 30
    if not re.fullmatch(r"[0-9]{6}", otp):
        return 0
    for t in (tick, tick - 1, tick + 1):
        if t > last and hmac.compare_digest(totp(secret, t), otp):
            return t
    return 0


def provision(org, name, admin_email, admin_name, password=None, role="admin"):
    with database(org, setup=True) as db:
        require(not db.one("SELECT 1 FROM institution"), "Institution already exists.", 409)
        db.execute("INSERT INTO institution(id,name) VALUES (?,?)", (org, clean(name)))
        person = uid()
        db.execute("INSERT INTO people(id,email,name,password,role,verified,created) VALUES(?,?,?,?,?,?,?)",
                   (person, email(admin_email), clean(admin_name), password_hash(password) if password else None,
                    role, int(bool(password)), now()))
        db.log(person, "Institution created", org)
        if not password:
            issue(db, person, email(admin_email))


def send_code(org, address, code):
    require(not core.PREVIEW)
    message = EmailMessage()
    message["From"] = os.getenv("PRESENZA_FROM") or "no-reply@presenza.invalid"
    message["To"] = address
    message["Subject"] = f"Presenza • {org} account verification"
    message.set_content(f"Your one-use code for {org} is {code}. It expires in 15 minutes. "
                        "If you did not request access, ignore this email. Never share this code.")
    host = os.getenv("PRESENZA_SMTP_HOST")
    if core.LOCAL and not host:
        outbox = core.DATA / "outbox"
        outbox.mkdir(exist_ok=True, mode=0o700)
        path = outbox / (uid() + ".eml")
        with path.open("xb") as stream:
            path.chmod(0o600)
            stream.write(message.as_bytes())
        return
    try:
        with smtplib.SMTP(host, int(os.getenv("PRESENZA_SMTP_PORT", "587")), timeout=8) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if os.getenv("PRESENZA_SMTP_USER"):
                smtp.login(os.environ["PRESENZA_SMTP_USER"], os.environ["PRESENZA_SMTP_PASSWORD"])
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as err:
        raise core.HTTPException(503, "Mail delivery unavailable. Contact the administrator.") from err


def issue(db, person, address):
    code = f"{secrets.randbelow(10**8):08d}"
    db.execute("DELETE FROM credentials WHERE person=? AND purpose='email'", (person,))
    db.execute("INSERT INTO credentials(digest,person,purpose,expires,created) VALUES(?,?,?,?,?)",
               (digest(f"{db.org}:{person}:{code}"), person, "email", now()+900, now()))
    send_code(db.org, address, code)


def cookie(request):
    org, _, token = request.cookies.get(COOKIE, "").partition(".")
    require(org and token, "Please sign in.", 401)
    if core.PREVIEW:
        from .preview import active
        require(active(org), "Demo ended. Please sign in again.", 401)
    return org, digest(token)


@contextmanager
def access(request, roles=(), write=False):
    org, token = cookie(request)
    with database(org, write=write) as db:
        person = db.one("""SELECT p.* FROM credentials c JOIN people p ON p.id=c.person
            WHERE c.digest=? AND c.purpose='session' AND c.expires>? AND p.active=1 AND p.verified=1""",
                        (token, now()))
        require(person, "Your session expired. Sign in again.", 401)
        require(not roles or person["role"] in roles)
        yield db, person


@router.post("/register")
def register(form: Account):
    addr = email(form.email)
    with database(form.org, write=True) as db:
        if not db.one("SELECT 1 FROM people WHERE email=?", (addr,)):
            person = uid()
            db.execute("INSERT INTO people(id,email,name,role,created) VALUES(?,?,?,'student',?)",
                       (person, addr, "New student", now()))
            issue(db, person, addr)
    return {"accepted": True}


@router.post("/recover")
def recover(form: Account):
    with database(form.org, write=True) as db:
        person = db.one("SELECT id FROM people WHERE email=? AND active=1", (email(form.email),))
        if person:
            issue(db, person["id"], email(form.email))
    return {"accepted": True}


@router.post("/activate")
def activate(form: Activation):
    success = False
    with database(form.org, write=True) as db:
        person = db.one("SELECT * FROM people WHERE email=? AND active=1", (email(form.email),))
        if person:
            pid = person["id"]
            hashed = digest(f"{form.org}:{pid}:{form.code}")
            if db.one("SELECT 1 FROM credentials WHERE digest=? AND purpose='email' AND expires>?",
                      (hashed, now())):
                name = clean(form.name) if form.name else person["name"]
                require(name != "New student", "Enter your full name.", 422)
                db.execute("""UPDATE people SET verified=1,password=?,name=?,locked=0,failed=0 WHERE id=?""",
                           (password_hash(form.password), name, pid))
                db.execute("DELETE FROM credentials WHERE person=?", (pid,))
                db.execute("DELETE FROM passkeys WHERE person=?", (pid,))
                db.log(pid, "Email confirmed and password set", pid)
                success = True
    require(success, "Invalid or expired code.", 400)
    return {"activated": True}


def issue_session(db, pid, tick, request, response):
    token = secrets.token_urlsafe(32)
    db.execute("UPDATE people SET failed=0,locked=0,mfa_last=? WHERE id=?", (tick, pid))
    db.execute("INSERT INTO credentials VALUES(?,?,?,?,?,?)",
               (digest(token), pid, "session", now()+HOURS*3600, now(),
                request.headers.get("user-agent", "")[:140]))
    db.log(pid, "Signed in", pid)
    response.set_cookie(COOKIE, f"{db.org}.{token}", httponly=True, samesite="strict",
                        secure=not core.LOCAL, max_age=HOURS*3600, path="/")


def failed_login(db, current):
    if current["locked"] <= now():
        n = current["failed"] + 1
        db.execute("UPDATE people SET failed=?,locked=? WHERE id=?",
                   (0 if n >= 5 else n, now()+300 if n >= 5 else 0, current["id"]))
        db.log(current["id"], "Sign-in failed", current["id"])


@router.post("/login")
def login(form: Login, request: Request, response: Response):
    addr = email(form.email)
    with database(form.org) as db:
        user = db.one("SELECT * FROM people WHERE email=?", (addr,))
    ok = bool(user and user["active"] and user["verified"] and user["locked"] <= now())
    if ok:
        ok = password_ok(form.password, user["password"])
    else:
        password_hash(secrets.token_urlsafe(20))
    if ok and user["mfa"]:
        secret = vault(form.org, "mfa:"+user["id"]).decrypt(user["mfa"]).decode()
        tick = match_tick(secret, form.otp, user["mfa_last"])
        ok = bool(tick)
    else:
        tick = 0
    if user:
        with database(form.org, write=True) as db:
            pid = user["id"]
            current = db.one("SELECT * FROM people WHERE id=?", (pid,), required=True)
            ok = (ok and current["active"] and current["locked"] <= now()
                  and user["password"] == current["password"] and user["mfa"] == current["mfa"]
                  and (not tick or tick > current["mfa_last"]))
            if ok:
                issue_session(db, pid, tick, request, response)
            else:
                failed_login(db, current)
    require(ok, "Sign-in failed. Check your details or retry in five minutes.", 401)
    return {"signed_in": True}


@router.post("/logout")
def logout(request: Request, response: Response, everywhere: bool = False):
    with access(request, write=True) as (db, p):
        if everywhere:
            db.execute("DELETE FROM credentials WHERE person=? AND purpose='session'", (p["id"],))
        else:
            db.execute("DELETE FROM credentials WHERE digest=?", (cookie(request)[1],))
        db.log(p["id"], "Signed out", p["id"], all_devices=everywhere)
    response.delete_cookie(COOKIE, secure=not core.LOCAL, httponly=True, samesite="strict")
    return {"signed_in": False}


class Profile(Form):
    name: str


@router.post("/profile")
def profile(form: Profile, request: Request):
    with access(request, write=True) as (db, p):
        db.execute("UPDATE people SET name=? WHERE id=?", (clean(form.name), p["id"]))
        db.log(p["id"], "Updated profile", p["id"])
    return {"saved": True}


class MFA(Form):
    password: str
    otp: str = ""
    action: str = Field(pattern="^(begin|enable|disable)$")


@router.post("/mfa")
def mfa(form: MFA, request: Request):
    with access(request, write=True) as (db, p):
        pid = p["id"]
        require(password_ok(form.password, p["password"]), "Check your password.")
        v = vault(db.org, "mfa:"+pid)
        if form.action == "begin":
            require(not p["mfa"])
            secret = base64.b32encode(os.urandom(20)).decode()
            db.execute("DELETE FROM credentials WHERE person=? AND purpose='setup'", (pid,))
            db.execute("INSERT INTO credentials VALUES(?,?,?,?,?,?)",
                       (uid(), pid, "setup", now()+300, now(), v.encrypt(secret.encode()).decode()))
            return {"uri": f"otpauth://totp/Presenza:{quote(p['email'])}?secret={secret}&issuer=Presenza"}
        if form.action == "enable":
            require(not p["mfa"])
            encrypted = db.one("""SELECT device FROM credentials WHERE person=? AND purpose='setup'
                                AND expires>?""", (pid, now()), required=True)["device"]
        else:
            encrypted = p["mfa"]
        require(encrypted)
        tick = match_tick(v.decrypt(encrypted).decode(), form.otp, p["mfa_last"])
        require(tick, "Enter a fresh authenticator code.")
        db.execute("UPDATE people SET mfa=?,mfa_last=? WHERE id=?",
                   (encrypted if form.action == "enable" else None, tick, pid))
        db.execute("DELETE FROM credentials WHERE person=? AND digest<>?", (pid, cookie(request)[1]))
        db.log(pid, "Authenticator " + form.action, pid)
    return {"saved": True}
