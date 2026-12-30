"""Discoverable WebAuthn credentials. No image or fingerprint leaves the authenticator."""
import base64
import json
import secrets
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Request, Response

from . import core
from .core import database, digest, now, require, uid, vault
from .identity import (Form, access, clean, cookie, failed_login, issue_session, match_tick,
                       password_ok)

router = APIRouter(prefix="/api/passkeys")
RP = urlparse(core.ORIGIN).hostname
PENDING = "pending" if core.LOCAL else "__Host-presenza-pending"
TTL = 120


class Password(Form):
    password: str
    otp: str = ""


class Workspace(Form):
    org: str


class Registration(Form):
    credential: dict[str, Any]
    name: str


class Assertion(Workspace):
    credential: dict[str, Any]
    otp: str = ""


def encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def factor(db, user, otp):
    if not user["mfa"]:
        return 0
    secret = vault(db.org, "mfa:"+user["id"]).decrypt(user["mfa"]).decode()
    return match_tick(secret, otp, user["mfa_last"])


def step_up(db, user, form):
    require(user["locked"] <= now() and password_ok(form.password, user["password"]),
            "Check your password and account status.")
    if user["mfa"]:
        tick = factor(db, user, form.otp)
        require(tick, "Enter a fresh authenticator code.")
        db.execute("UPDATE people SET mfa_last=? WHERE id=?", (tick, user["id"]))


def begin(db, purpose, binding, response):
    require(RP != "127.0.0.1", "Configure localhost or an HTTPS domain for passkeys.", 409)
    challenge = secrets.token_bytes(32)
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM passkey_prompts WHERE expires<=?", (now(),))
    db.execute("INSERT INTO passkey_prompts VALUES(?,?,?,?,?)",
               (digest(token), encode(challenge), purpose, binding, now()+TTL))
    response.set_cookie(PENDING, token, httponly=True, secure=not core.LOCAL,
                        samesite="strict", max_age=TTL, path="/")
    return challenge


def consume(org, purpose, binding, request):
    # Commit consumption even if the credential subsequently fails verification.
    token = digest(request.cookies.get(PENDING, ""))
    with database(org, write=True) as db:
        row = db.one("""SELECT challenge FROM passkey_prompts WHERE digest=? AND purpose=?
                        AND binding=? AND expires>?""", (token, purpose, binding, now()))
        require(row, "Passkey prompt expired. Start again.", 400)
        db.execute("DELETE FROM passkey_prompts WHERE digest=?", (token,))
        return decode(row["challenge"])


def verified(verify, credential, challenge, **kwargs):
    from webauthn.helpers.exceptions import WebAuthnException
    try:
        return verify(credential=credential, expected_challenge=challenge, expected_rp_id=RP,
                      expected_origin=core.ORIGIN, require_user_verification=True, **kwargs)
    except (WebAuthnException, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise core.HTTPException(400, "Could not verify this passkey. Start again.") from exc


@router.post("/register")
def register(form: Password, request: Request, response: Response):
    from webauthn import generate_registration_options, options_to_json
    from webauthn.helpers.structs import (AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor,
                                          ResidentKeyRequirement, UserVerificationRequirement)
    with access(request, write=True) as (db, user):
        step_up(db, user, form)
        keys = db.rows("SELECT credential FROM passkeys WHERE person=?", (user["id"],))
        require(len(keys) < 8, "Remove an existing passkey first.", 409)
        options = generate_registration_options(
            rp_id=RP, rp_name="Presenza", user_name=user["email"]+" · "+db.org,
            user_id=user["id"].encode(), user_display_name=user["name"],
            challenge=begin(db, "register", cookie(request)[1], response), timeout=TTL*1000,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED, require_resident_key=True,
                user_verification=UserVerificationRequirement.REQUIRED),
            exclude_credentials=[PublicKeyCredentialDescriptor(id=decode(k["credential"])) for k in keys])
        return json.loads(options_to_json(options))


@router.post("/save")
def save(form: Registration, request: Request):
    from webauthn import verify_registration_response
    org, binding = cookie(request)
    challenge = consume(org, "register", binding, request)
    result = verified(verify_registration_response, form.credential, challenge)
    with access(request, write=True) as (db, user):
        require(user["locked"] <= now())
        require(db.one("SELECT count(*) AS n FROM passkeys WHERE person=?", (user["id"],))["n"] < 8)
        db.execute("INSERT INTO passkeys VALUES(?,?,?,?,?,?,?,NULL)",
                   (uid(), user["id"], clean(form.name, 45), encode(result.credential_id),
                    encode(result.credential_public_key), result.sign_count, now()))
        db.log(user["id"], "Passkey registered", user["id"])
        db.notify(user["id"], "A passkey was added to your account. Review My account if unexpected.")
    return {"saved": True}


@router.post("/start")
def start(form: Workspace, response: Response):
    from webauthn import generate_authentication_options, options_to_json
    from webauthn.helpers.structs import UserVerificationRequirement
    with database(form.org, write=True) as db:
        options = generate_authentication_options(
            rp_id=RP, challenge=begin(db, "login", "", response), timeout=TTL*1000,
            user_verification=UserVerificationRequirement.REQUIRED)
        return json.loads(options_to_json(options))


@router.post("/finish")
def finish(form: Assertion, request: Request, response: Response):
    from webauthn import verify_authentication_response
    challenge = consume(form.org, "login", "", request)
    item = form.credential
    require(isinstance(item.get("id"), str) and isinstance(item.get("response"), dict),
            "Invalid passkey response.", 400)
    with database(form.org, write=True) as db:
        key = db.one("SELECT * FROM passkeys WHERE credential=?", (item["id"],))
        require(key and item["response"].get("userHandle") == encode(key["person"].encode()),
                "No matching passkey in this institution.", 401)
        user = db.one("SELECT * FROM people WHERE id=? AND verified=1 AND active=1 AND locked<=?",
                      (key["person"], now()))
        require(user, "Sign-in unavailable.", 401)
        result = verified(verify_authentication_response, item, challenge,
                          credential_public_key=decode(key["public_key"]),
                          credential_current_sign_count=key["counter"])
        require(encode(result.credential_id) == key["credential"])
        db.execute("UPDATE passkeys SET counter=? WHERE id=?", (result.new_sign_count, key["id"]))
        tick = factor(db, user, form.otp)
        if user["mfa"] and not tick:
            failed_login(db, user)
        else:
            db.execute("UPDATE passkeys SET last_used=? WHERE id=?", (now(), key["id"]))
            issue_session(db, user["id"], tick, request, response)
            db.log(user["id"], "Passkey verified", user["id"])
            return {"signed_in": True}
    raise core.HTTPException(401, "Enter a fresh authenticator code and try again.")


@router.post("/{key_id}/remove")
def remove(key_id: str, form: Password, request: Request):
    with access(request, write=True) as (db, user):
        step_up(db, user, form)
        require(db.execute("DELETE FROM passkeys WHERE person=? AND id=?",
                           (user["id"], key_id)).rowcount, "Passkey not found.", 404)
        db.execute("DELETE FROM credentials WHERE person=? AND purpose='session' AND digest<>?",
                   (user["id"], cookie(request)[1]))
        db.log(user["id"], "Passkey removed", user["id"])
    return {"saved": True}
