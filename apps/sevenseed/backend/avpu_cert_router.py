"""AVPU practice assessments graded on the server, with records anyone can check.

The browser never sees the answer key: it gets the questions with options in a
shuffled order and a signed exam token. The server grades the answers, and a
signed-in learner who scores 80% or more gets a completion record with a random
ID. ``/api/certificates/verify/{id}`` lets anyone confirm that the record exists,
has not been changed and has not been withdrawn. These are self-paced practice
assessments, not proctored exams, and the pages say so.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import random
import secrets
import time
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from sevenseed_common import jobs

router = APIRouter(prefix="/api/certificates", tags=["avpu-certificates"])

PASS_PCT = 80
EXAM_TTL = 3600
TRACKS = {
    "ai": ("AI Systems & Prompt Engineering", "AIE"),
    "web": ("Full-Stack Web Architecture & UI", "FSD"),
    "ux": ("UX Architecture & Cognitive Heuristics", "UXD"),
    "growth": ("Growth Engineering & Metrics", "GEM"),
}
_BANKS = json.loads((Path(__file__).with_name("avpu_exams.json")).read_text(encoding="utf-8"))
_ready = False


def _me():
    from auth.auth_router import get_current_user_and_workspace
    return get_current_user_and_workspace


def _key() -> bytes:
    s = (os.getenv("AVPU_CERT_SECRET") or "").strip()
    if not s:
        from auth.security import JWT_SECRET
        s = "avpu-cert:" + JWT_SECRET
    return s.encode()


def _mac(text: str) -> str:
    return base64.urlsafe_b64encode(hmac.new(_key(), text.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def _optional_uid(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    token = auth[7:].strip() if auth.startswith("Bearer ") else request.cookies.get("access_token", "")
    try:
        from auth.security import decode_access_token
        payload = decode_access_token(token) if token else None
    except Exception:
        payload = None
    return str(payload["sub"]) if payload and payload.get("sub") else ""


def _db():
    global _ready
    con = jobs._c()
    if not _ready:
        with con:
            con.execute("""CREATE TABLE IF NOT EXISTS avpu_certificates(
                id TEXT PRIMARY KEY, owner_uid TEXT NOT NULL, name TEXT NOT NULL, track TEXT NOT NULL,
                correct INTEGER, total INTEGER, score INTEGER, issued TEXT, sig TEXT, revoked INTEGER DEFAULT 0)""")
            con.execute("CREATE TABLE IF NOT EXISTS avpu_exam_used(nonce TEXT PRIMARY KEY, t REAL)")
        _ready = True
        con = jobs._c()
    return con


def _sig_text(r: dict) -> str:
    return f"{r['id']}|{r['name']}|{r['track']}|{r['score']}|{r['issued']}"


# ── exam ──────────────────────────────────────────────────────────────────
@router.get("/exam/{track}")
def exam(track: str, request: Request):
    if track not in TRACKS:
        raise HTTPException(404, "Unknown assessment.")
    bank = _BANKS[track]
    rng = random.SystemRandom()
    perm = []
    questions = []
    for q in bank:
        order = list(range(len(q["opts"])))
        rng.shuffle(order)
        perm.append(order)
        questions.append({"q": q["q"], "opts": [q["opts"][i] for i in order]})
    body = {"t": track, "u": _optional_uid(request), "p": perm, "n": secrets.token_hex(8), "iat": int(time.time())}
    raw = base64.urlsafe_b64encode(json.dumps(body, separators=(",", ":")).encode()).decode().rstrip("=")
    return {"track": track, "title": TRACKS[track][0], "pass_pct": PASS_PCT,
            "questions": questions, "token": raw + "." + _mac(raw)}


class SubmitReq(BaseModel):
    token: str
    answers: list[int]
    name: Optional[str] = ""


@router.post("/submit")
def submit(req: SubmitReq, request: Request):
    raw, _, mac = req.token.partition(".")
    if not raw or not hmac.compare_digest(_mac(raw), mac):
        raise HTTPException(400, "This assessment session is not valid. Start the assessment again.")
    try:
        body = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
    except Exception:
        raise HTTPException(400, "This assessment session is not valid. Start the assessment again.")
    if time.time() - body["iat"] > EXAM_TTL:
        raise HTTPException(400, "This assessment session expired after an hour. Start it again.")
    track, perm = body["t"], body["p"]
    bank = _BANKS[track]
    if len(req.answers) != len(bank):
        raise HTTPException(400, "Answer every question before submitting.")
    uid = _optional_uid(request)
    if body.get("u") and body["u"] != uid:
        raise HTTPException(400, "This assessment was started from a different account.")
    with _db() as con:
        try:
            con.execute("INSERT INTO avpu_exam_used(nonce, t) VALUES(?,?)", (body["n"], time.time()))
        except Exception:
            raise HTTPException(409, "These answers were already submitted. Start a new attempt to try again.")
        con.execute("DELETE FROM avpu_exam_used WHERE t<?", (time.time() - 2 * EXAM_TTL,))

    review = []
    correct = 0
    for i, q in enumerate(bank):
        shown = req.answers[i]
        picked = perm[i][shown] if 0 <= shown < len(perm[i]) else -1
        ok = picked == q["correct"]
        correct += ok
        review.append({"q": q["q"], "your_answer": q["opts"][picked] if picked >= 0 else "",
                       "correct": ok, "answer": q["opts"][q["correct"]], "why": q["expl"]})
    score = round(100 * correct / len(bank))
    out = {"track": track, "title": TRACKS[track][0], "correct": correct, "total": len(bank),
           "score": score, "passed": score >= PASS_PCT, "review": review, "record": None}
    if not out["passed"]:
        return out
    if not uid:
        out["note"] = "Sign in to your Sevenseed account before the assessment to receive a record others can check."
        return out
    name = " ".join((req.name or "").split())[:80] or "AVPU learner"
    rec = {"id": f"AVPU-{TRACKS[track][1]}-{secrets.token_hex(5).upper()}", "name": name, "track": track,
           "score": score, "issued": time.strftime("%Y-%m-%d", time.gmtime())}
    rec["sig"] = _mac(_sig_text(rec))
    with _db() as con:
        con.execute("INSERT INTO avpu_certificates(id, owner_uid, name, track, correct, total, score, issued, sig) "
                    "VALUES(?,?,?,?,?,?,?,?,?)",
                    (rec["id"], uid, name, track, correct, len(bank), score, rec["issued"], rec["sig"]))
    out["record"] = {**rec, "title": TRACKS[track][0], "verify_url": f"/avpu/verify.html?id={rec['id']}"}
    return out


# ── records ───────────────────────────────────────────────────────────────
def _public(r: dict) -> dict:
    intact = hmac.compare_digest(_mac(_sig_text(r)), r["sig"] or "")
    status = "withdrawn" if r["revoked"] else ("valid" if intact else "altered")
    return {"id": r["id"], "name": r["name"], "track": r["track"], "title": TRACKS.get(r["track"], ("",))[0],
            "score": r["score"], "correct": r["correct"], "total": r["total"], "issued": r["issued"], "status": status}


@router.get("/verify/{cert_id}")
def verify(cert_id: str):
    with _db() as con:
        row = con.execute("SELECT * FROM avpu_certificates WHERE id=?", (cert_id.strip().upper()[:40],)).fetchone()
    if not row:
        return {"status": "not_found", "id": cert_id[:40]}
    return _public(dict(row))


@router.get("/mine")
def mine(uw=Depends(_me())):
    user = uw[0]
    with _db() as con:
        rows = con.execute("SELECT * FROM avpu_certificates WHERE owner_uid=? ORDER BY issued DESC, id",
                           (str(user.id),)).fetchall()
    return {"records": [_public(dict(r)) for r in rows]}


class IdReq(BaseModel):
    id: str


@router.post("/withdraw")
def withdraw(req: IdReq, uw=Depends(_me())):
    user = uw[0]
    with _db() as con:
        n = con.execute("UPDATE avpu_certificates SET revoked=1 WHERE id=? AND owner_uid=?",
                        (req.id.strip().upper(), str(user.id))).rowcount
    if not n:
        raise HTTPException(404, "No record with that ID on your account.")
    return {"ok": True}
