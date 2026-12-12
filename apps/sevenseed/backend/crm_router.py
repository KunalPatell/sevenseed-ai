# -*- coding: utf-8 -*-
"""Sevenseed Universal CRM backend.

Raw SQLite CRM router with optional JWT auth scoping. Every record is tagged
with ``owner_id`` (the signed-in user's id, or ``"anon"`` when no session is
present) and all list/get/mutate operations are scoped to that owner.
"""
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, Header, Cookie
from pydantic import BaseModel
import sqlite3, os, datetime, uuid as _uuid

router = APIRouter()

HERE = os.path.dirname(os.path.abspath(__file__))
try:
    from app import config as _cfg
    DB_PATH = _cfg.DB_PATH
except Exception:
    DB_PATH = os.path.join(HERE, "db.sqlite3")


# -- Auth dependency ----------------------------------------------------------
try:
    from auth.auth_router import get_current_user_and_workspace as _gcuw
    from db.db import get_db as _get_db
except Exception:
    _gcuw = None

    def _get_db():
        return None


class _AnonUser:
    id = "anon"
    email = "anon@sevenseed.local"
    is_active = True


class _AnonWorkspace:
    id = "ws-anon"
    name = "Local Workspace"
    plan_tier = "FREE_BYOK"


def _anon_user():
    return _AnonUser(), _AnonWorkspace()


def get_crm_user(
    authorization: Optional[str] = Header(None),
    access_token: Optional[str] = Cookie(None),
    db = Depends(_get_db),
):
    token = ""
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()
    token = token or (access_token or "").strip()
    # CRM records hold other people's names, emails and phones, so there is no
    # shared anonymous bucket: every call must come from a signed-in account.
    if not token or _gcuw is None:
        raise HTTPException(status_code=401, detail="Sign in to use the CRM")
    return _gcuw(authorization=authorization, access_token=access_token, db=db)


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _add_column(table: str, column: str, typ: str = "TEXT"):
    try:
        with _db() as c:
            cols = {r["name"] for r in c.execute("PRAGMA table_info(" + table + ")")}
            if column not in cols:
                c.execute("ALTER TABLE " + table + " ADD COLUMN " + column + " " + typ)
                c.commit()
    except Exception as e:
        print(f"[CRM migrate] {table}.{column}: {e}")


_CONTACT_COLS = ["id", "first_name", "last_name", "email", "phone", "job_title", "company_id",
                 "linkedin_url", "twitter_url", "avatar_url", "source", "status", "tags", "notes",
                 "owner_id", "created_at", "updated_at"]
_CONTACTS_SQL = (
    "CREATE TABLE crm_contacts (id TEXT PRIMARY KEY, first_name TEXT NOT NULL, last_name TEXT, "
    "email TEXT NOT NULL, phone TEXT, job_title TEXT, company_id TEXT, linkedin_url TEXT, twitter_url TEXT, "
    "avatar_url TEXT, source TEXT, status TEXT DEFAULT 'lead', tags TEXT, notes TEXT, owner_id TEXT, "
    "created_at TEXT, updated_at TEXT)"
)


def init_crm():
    try:
        with _db() as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS crm_companies (id TEXT PRIMARY KEY, name TEXT NOT NULL, domain TEXT, industry TEXT, size TEXT, website TEXT, phone TEXT, address TEXT, notes TEXT, tags TEXT, created_at TEXT, updated_at TEXT)"
            )
            c.execute(_CONTACTS_SQL.replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ", 1))
            c.execute(
                "CREATE TABLE IF NOT EXISTS crm_deals (id TEXT PRIMARY KEY, title TEXT NOT NULL, amount INTEGER DEFAULT 0, currency TEXT DEFAULT 'USD', stage TEXT DEFAULT 'prospect', probability INTEGER DEFAULT 10, expected_close_date TEXT, contact_id TEXT, company_id TEXT, owner_id TEXT, source TEXT, description TEXT, tags TEXT, created_at TEXT, updated_at TEXT)"
            )
            c.execute(
                "CREATE TABLE IF NOT EXISTS crm_activities (id TEXT PRIMARY KEY, type TEXT NOT NULL, subject TEXT NOT NULL, description TEXT, contact_id TEXT, deal_id TEXT, user_id TEXT, activity_date TEXT, created_at TEXT)"
            )
            c.execute(
                "CREATE TABLE IF NOT EXISTS crm_tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT, status TEXT DEFAULT 'todo', priority TEXT DEFAULT 'medium', due_date TEXT, contact_id TEXT, deal_id TEXT, assigned_to TEXT, owner_id TEXT, completed_at TEXT, created_at TEXT, updated_at TEXT)"
            )
            c.execute("DELETE FROM crm_tasks WHERE id IN ('task-1','task-2','task-3')")
            c.execute("DELETE FROM crm_deals WHERE id IN ('deal-1','deal-2','deal-3','deal-4','deal-5')")
            c.execute("DELETE FROM crm_contacts WHERE id IN ('cont-1','cont-2','cont-3','cont-4')")
            c.execute("DELETE FROM crm_companies WHERE id IN ('comp-1','comp-2','comp-3','comp-4')")
            c.commit()
    except Exception as e:
        print(f"[CRM init] {e}")
    _add_column("crm_contacts", "owner_id")
    _add_column("crm_companies", "owner_id")
    _add_column("crm_tasks", "owner_id")
    _per_owner_email()


def _per_owner_email():
    """Old tables made email UNIQUE across every account, so one user's
    contact blocked (and revealed) the same email for everyone else. Rebuild
    the table once so email is unique per owner instead."""
    try:
        with _db() as c:
            row = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='crm_contacts'").fetchone()
            if row and "UNIQUE" in (row["sql"] or "").upper():
                cols = [r["name"] for r in c.execute("PRAGMA table_info(crm_contacts)")]
                c.execute("ALTER TABLE crm_contacts RENAME TO crm_contacts_old")
                c.execute(_CONTACTS_SQL)
                keep = [x for x in cols if x in _CONTACT_COLS]
                c.execute("INSERT INTO crm_contacts (" + ",".join(keep) + ") SELECT " + ",".join(keep) + " FROM crm_contacts_old")
                c.execute("DROP TABLE crm_contacts_old")
            for ix in c.execute("PRAGMA index_list(crm_contacts)").fetchall():
                cols = [r["name"] for r in c.execute("PRAGMA index_info(" + ix["name"] + ")")]
                if ix["unique"] and cols == ["email"] and not ix["name"].startswith("sqlite_"):
                    c.execute("DROP INDEX " + ix["name"])
                    c.execute("CREATE INDEX IF NOT EXISTS " + ix["name"] + " ON crm_contacts(email)")
            c.execute("CREATE UNIQUE INDEX IF NOT EXISTS crm_contacts_owner_email ON crm_contacts(owner_id, email)")
            c.commit()
    except Exception as e:
        print(f"[CRM migrate] contacts email: {e}")


init_crm()


# -- Request schemas ----------------------------------------------------------
class CRMContactReq(BaseModel):
    first_name: str
    last_name: str = ""
    email: str
    phone: str = ""
    job_title: str = ""
    company_id: Optional[str] = None
    source: str = "website"
    status: str = "lead"
    tags: str = ""
    notes: str = ""


class CRMCompanyReq(BaseModel):
    name: str
    domain: str = ""
    industry: str = ""
    size: str = ""
    website: str = ""
    phone: str = ""
    address: str = ""
    notes: str = ""
    tags: str = ""


class CRMDealReq(BaseModel):
    title: str
    amount: int = 0
    currency: str = "USD"
    stage: str = "prospect"
    probability: int = 10
    contact_id: Optional[str] = None
    company_id: Optional[str] = None
    expected_close_date: Optional[str] = None
    source: str = ""
    description: str = ""
    tags: str = ""


class CRMDealUpdateReq(BaseModel):
    title: Optional[str] = None
    amount: Optional[int] = None
    stage: Optional[str] = None
    probability: Optional[int] = None
    description: Optional[str] = None


class CRMTaskReq(BaseModel):
    title: str
    description: str = ""
    status: str = "todo"
    priority: str = "medium"
    due_date: Optional[str] = None
    contact_id: Optional[str] = None
    deal_id: Optional[str] = None


class CRMTaskUpdateReq(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None


class CRMActivityReq(BaseModel):
    type: str = "note"
    subject: str
    description: str = ""
    contact_id: Optional[str] = None
    deal_id: Optional[str] = None


# -- Helpers ------------------------------------------------------------------
_STAGE_PROBS = {"prospect": 20, "qualified": 45, "proposal": 70, "negotiation": 85, "won": 100, "lost": 0}


def _like(q: str) -> str:
    return "%" + q.lower() + "%"


# -- Dashboard ----------------------------------------------------------------
@router.get('/api/crm/dashboard')
def crm_dashboard(current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            o = user.id
            contacts = c.execute("SELECT COUNT(*) FROM crm_contacts WHERE owner_id = ?", (o,)).fetchone()[0]
            companies = c.execute("SELECT COUNT(*) FROM crm_companies WHERE owner_id = ?", (o,)).fetchone()[0]
            deals = c.execute("SELECT COUNT(*) FROM crm_deals WHERE owner_id = ?", (o,)).fetchone()[0]
            tasks = c.execute("SELECT COUNT(*) FROM crm_tasks WHERE (owner_id = ? OR assigned_to = ?) AND status != 'done'", (o, o)).fetchone()[0]
            total_value = c.execute("SELECT COALESCE(SUM(amount),0) FROM crm_deals WHERE owner_id = ? AND stage != 'lost'", (o,)).fetchone()[0]
            won_value = c.execute("SELECT COALESCE(SUM(amount),0) FROM crm_deals WHERE owner_id = ? AND stage = 'won'", (o,)).fetchone()[0]
            pipeline = []
            for row in c.execute("SELECT stage, COUNT(*) as cnt, COALESCE(SUM(amount),0) as total FROM crm_deals WHERE owner_id = ? GROUP BY stage", (o,)):
                pipeline.append(dict(row))
            return {"contacts": contacts, "companies": companies, "deals": deals, "tasks": tasks,
                    "total_value": total_value, "won_value": won_value, "pipeline": pipeline}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -- Contacts -----------------------------------------------------------------
@router.get('/api/crm/contacts')
def crm_list_contacts(current_user: tuple = Depends(get_crm_user), q: Optional[str] = None,
                      status: Optional[str] = None, limit: int = 50, offset: int = 0):
    user, _ = current_user
    try:
        with _db() as c:
            sql = "SELECT * FROM crm_contacts WHERE owner_id = ?"
            params: List[Any] = [user.id]
            if q:
                sql += " AND (lower(coalesce(first_name,'') || ' ' || coalesce(last_name,'')) LIKE ? OR lower(email) LIKE ? OR lower(job_title) LIKE ? OR lower(tags) LIKE ?)"
                like = _like(q)
                params += [like, like, like, like]
            if status:
                sql += " AND status = ?"
                params.append(status)
            sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
            params += [limit, offset]
            rows = c.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get('/api/crm/contacts/{contact_id}')
def crm_get_contact(contact_id: str, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            row = c.execute("SELECT * FROM crm_contacts WHERE id = ? AND owner_id = ?", (contact_id, user.id)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Contact not found")
            return dict(row)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post('/api/crm/contacts')
def crm_create_contact(r: CRMContactReq, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    o = user.id
    cid = str(_uuid.uuid4())
    now = _now_iso()
    email = r.email.strip().lower()
    try:
        with _db() as c:
            existing = c.execute("SELECT id FROM crm_contacts WHERE email = ? AND owner_id = ?", (email, o)).fetchone()
            if existing:
                cid = existing["id"]
                c.execute(
                    "UPDATE crm_contacts SET first_name=?, last_name=?, phone=?, job_title=?, company_id=?, source=?, status=?, tags=?, notes=?, updated_at=? WHERE id = ? AND owner_id = ?",
                    (r.first_name, r.last_name, r.phone, r.job_title, r.company_id, r.source, r.status, r.tags, r.notes, now, cid, o),
                )
            else:
                c.execute(
                    "INSERT INTO crm_contacts (id,first_name,last_name,email,phone,job_title,company_id,source,status,tags,notes,owner_id,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (cid, r.first_name, r.last_name, email, r.phone, r.job_title, r.company_id, r.source, r.status, r.tags, r.notes, o, now, now),
                )
            c.commit()
        return {"id": cid, "ok": True}
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="A contact with this email already exists.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch('/api/crm/contacts/{contact_id}')
@router.put('/api/crm/contacts/{contact_id}')
def crm_update_contact(contact_id: str, r: CRMContactReq, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    now = _now_iso()
    try:
        with _db() as c:
            row = c.execute("SELECT * FROM crm_contacts WHERE id = ? AND owner_id = ?", (contact_id, user.id)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Contact not found")
            email = r.email.strip().lower() if r.email else row["email"]
            c.execute(
                "UPDATE crm_contacts SET first_name=?, last_name=?, email=?, phone=?, job_title=?, company_id=?, source=?, status=?, tags=?, notes=?, updated_at=? WHERE id = ? AND owner_id = ?",
                (r.first_name, r.last_name, email, r.phone, r.job_title, r.company_id, r.source, r.status, r.tags, r.notes, now, contact_id, user.id),
            )
            c.commit()
            updated = c.execute("SELECT * FROM crm_contacts WHERE id = ? AND owner_id = ?", (contact_id, user.id)).fetchone()
            return {"ok": True, "contact": dict(updated)}
    except HTTPException:
        raise
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="A contact with this email already exists.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete('/api/crm/contacts/{contact_id}')
def crm_delete_contact(contact_id: str, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            cur = c.execute("DELETE FROM crm_contacts WHERE id = ? AND owner_id = ?", (contact_id, user.id))
            c.commit()
            return {"ok": True, "deleted": cur.rowcount > 0}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -- Companies ----------------------------------------------------------------
@router.get('/api/crm/companies')
def crm_list_companies(current_user: tuple = Depends(get_crm_user), q: Optional[str] = None,
                       limit: int = 50, offset: int = 0):
    user, _ = current_user
    try:
        with _db() as c:
            sql = "SELECT * FROM crm_companies WHERE owner_id = ?"
            params: List[Any] = [user.id]
            if q:
                sql += " AND (lower(name) LIKE ? OR lower(domain) LIKE ? OR lower(industry) LIKE ? OR lower(tags) LIKE ?)"
                like = _like(q)
                params += [like, like, like, like]
            sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
            params += [limit, offset]
            rows = c.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get('/api/crm/companies/{company_id}')
def crm_get_company(company_id: str, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            row = c.execute("SELECT * FROM crm_companies WHERE id = ? AND owner_id = ?", (company_id, user.id)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Company not found")
            return dict(row)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post('/api/crm/companies')
def crm_create_company(r: CRMCompanyReq, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    cid = str(_uuid.uuid4())
    now = _now_iso()
    try:
        with _db() as c:
            c.execute(
                "INSERT INTO crm_companies (id,name,domain,industry,size,website,phone,address,notes,tags,owner_id,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (cid, r.name, r.domain, r.industry, r.size, r.website, r.phone, r.address, r.notes, r.tags, user.id, now, now),
            )
            c.commit()
        return {"id": cid, "ok": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch('/api/crm/companies/{company_id}')
@router.put('/api/crm/companies/{company_id}')
def crm_update_company(company_id: str, r: CRMCompanyReq, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    now = _now_iso()
    try:
        with _db() as c:
            row = c.execute("SELECT * FROM crm_companies WHERE id = ? AND owner_id = ?", (company_id, user.id)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Company not found")
            c.execute(
                "UPDATE crm_companies SET name=?, domain=?, industry=?, size=?, website=?, phone=?, address=?, notes=?, tags=?, updated_at=? WHERE id = ? AND owner_id = ?",
                (r.name, r.domain, r.industry, r.size, r.website, r.phone, r.address, r.notes, r.tags, now, company_id, user.id),
            )
            c.commit()
            updated = c.execute("SELECT * FROM crm_companies WHERE id = ? AND owner_id = ?", (company_id, user.id)).fetchone()
            return {"ok": True, "company": dict(updated)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete('/api/crm/companies/{company_id}')
def crm_delete_company(company_id: str, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            cur = c.execute("DELETE FROM crm_companies WHERE id = ? AND owner_id = ?", (company_id, user.id))
            c.commit()
            return {"ok": True, "deleted": cur.rowcount > 0}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -- Deals --------------------------------------------------------------------
@router.get('/api/crm/deals')
def crm_list_deals(current_user: tuple = Depends(get_crm_user), q: Optional[str] = None,
                   stage: Optional[str] = None, limit: int = 50, offset: int = 0):
    user, _ = current_user
    try:
        with _db() as c:
            sql = "SELECT * FROM crm_deals WHERE owner_id = ?"
            params: List[Any] = [user.id]
            if q:
                sql += " AND (lower(title) LIKE ? OR lower(tags) LIKE ? OR lower(description) LIKE ?)"
                like = _like(q)
                params += [like, like, like]
            if stage:
                sql += " AND stage = ?"
                params.append(stage)
            sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
            params += [limit, offset]
            rows = c.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get('/api/crm/deals/{deal_id}')
def crm_get_deal(deal_id: str, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            row = c.execute("SELECT * FROM crm_deals WHERE id = ? AND owner_id = ?", (deal_id, user.id)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Deal not found")
            return dict(row)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post('/api/crm/deals')
def crm_create_deal(r: CRMDealReq, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    did = str(_uuid.uuid4())
    now = _now_iso()
    prob = r.probability if r.probability is not None else _STAGE_PROBS.get(r.stage, 10)
    try:
        with _db() as c:
            c.execute(
                "INSERT INTO crm_deals (id,title,amount,currency,stage,probability,contact_id,company_id,expected_close_date,source,description,tags,owner_id,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (did, r.title, r.amount, r.currency, r.stage, prob, r.contact_id, r.company_id, r.expected_close_date, r.source, r.description, r.tags, user.id, now, now),
            )
            c.commit()
        return {"id": did, "ok": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch('/api/crm/deals/{deal_id}')
@router.put('/api/crm/deals/{deal_id}')
def crm_update_deal(deal_id: str, r: CRMDealUpdateReq, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    now = _now_iso()
    try:
        with _db() as c:
            row = c.execute("SELECT * FROM crm_deals WHERE id = ? AND owner_id = ?", (deal_id, user.id)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Deal not found")
            curr = dict(row)
            new_title = r.title if r.title is not None else curr["title"]
            new_amount = r.amount if r.amount is not None else curr["amount"]
            new_stage = r.stage if r.stage is not None else curr["stage"]
            new_prob = r.probability if r.probability is not None else _STAGE_PROBS.get(new_stage, curr["probability"])
            new_desc = r.description if r.description is not None else curr["description"]
            c.execute(
                "UPDATE crm_deals SET title=?, amount=?, stage=?, probability=?, description=?, updated_at=? WHERE id = ? AND owner_id = ?",
                (new_title, new_amount, new_stage, new_prob, new_desc, now, deal_id, user.id),
            )
            c.commit()
            updated = c.execute("SELECT * FROM crm_deals WHERE id = ? AND owner_id = ?", (deal_id, user.id)).fetchone()
            return {"ok": True, "deal": dict(updated)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete('/api/crm/deals/{deal_id}')
def crm_delete_deal(deal_id: str, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            cur = c.execute("DELETE FROM crm_deals WHERE id = ? AND owner_id = ?", (deal_id, user.id))
            c.commit()
            return {"ok": True, "deleted": cur.rowcount > 0}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -- Tasks --------------------------------------------------------------------
@router.get('/api/crm/tasks')
def crm_list_tasks(current_user: tuple = Depends(get_crm_user), q: Optional[str] = None,
                   status: Optional[str] = None, limit: int = 50, offset: int = 0):
    user, _ = current_user
    try:
        with _db() as c:
            sql = "SELECT * FROM crm_tasks WHERE owner_id = ?"
            params: List[Any] = [user.id]
            if q:
                sql += " AND (lower(title) LIKE ? OR lower(description) LIKE ?)"
                like = _like(q)
                params += [like, like]
            if status:
                sql += " AND status = ?"
                params.append(status)
            sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
            params += [limit, offset]
            rows = c.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get('/api/crm/tasks/{task_id}')
def crm_get_task(task_id: str, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            row = c.execute("SELECT * FROM crm_tasks WHERE id = ? AND owner_id = ?", (task_id, user.id)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Task not found")
            return dict(row)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post('/api/crm/tasks')
def crm_create_task(r: CRMTaskReq, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    tid = str(_uuid.uuid4())
    now = _now_iso()
    try:
        with _db() as c:
            c.execute(
                "INSERT INTO crm_tasks (id,title,description,status,priority,due_date,contact_id,deal_id,owner_id,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (tid, r.title, r.description, r.status, r.priority, r.due_date, r.contact_id, r.deal_id, user.id, now, now),
            )
            c.commit()
        return {"id": tid, "ok": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch('/api/crm/tasks/{task_id}')
@router.put('/api/crm/tasks/{task_id}')
def crm_update_task(task_id: str, r: CRMTaskUpdateReq, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    now = _now_iso()
    try:
        with _db() as c:
            row = c.execute("SELECT * FROM crm_tasks WHERE id = ? AND owner_id = ?", (task_id, user.id)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Task not found")
            curr = dict(row)
            new_title = r.title if r.title is not None else curr["title"]
            new_status = r.status if r.status is not None else curr["status"]
            new_prio = r.priority if r.priority is not None else curr["priority"]
            completed_at = now if new_status == "done" else curr.get("completed_at")
            c.execute(
                "UPDATE crm_tasks SET title=?, status=?, priority=?, completed_at=?, updated_at=? WHERE id = ? AND owner_id = ?",
                (new_title, new_status, new_prio, completed_at, now, task_id, user.id),
            )
            c.commit()
            updated = c.execute("SELECT * FROM crm_tasks WHERE id = ? AND owner_id = ?", (task_id, user.id)).fetchone()
            return {"ok": True, "task": dict(updated)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete('/api/crm/tasks/{task_id}')
def crm_delete_task(task_id: str, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            cur = c.execute("DELETE FROM crm_tasks WHERE id = ? AND owner_id = ?", (task_id, user.id))
            c.commit()
            return {"ok": True, "deleted": cur.rowcount > 0}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -- Activities ---------------------------------------------------------------
@router.get('/api/crm/activities')
def crm_list_activities(current_user: tuple = Depends(get_crm_user), q: Optional[str] = None,
                        limit: int = 50, offset: int = 0):
    user, _ = current_user
    try:
        with _db() as c:
            sql = "SELECT * FROM crm_activities WHERE user_id = ?"
            params: List[Any] = [user.id]
            if q:
                sql += " AND (lower(subject) LIKE ? OR lower(description) LIKE ?)"
                like = _like(q)
                params += [like, like]
            sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
            params += [limit, offset]
            rows = c.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post('/api/crm/activities')
def crm_create_activity(r: CRMActivityReq, current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    aid = str(_uuid.uuid4())
    now = _now_iso()
    try:
        with _db() as c:
            c.execute(
                "INSERT INTO crm_activities (id,type,subject,description,contact_id,deal_id,user_id,activity_date,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (aid, r.type, r.subject, r.description, r.contact_id, r.deal_id, user.id, now, now),
            )
            c.commit()
        return {"id": aid, "ok": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -- Import / Export ----------------------------------------------------------
@router.post('/api/crm/import/contacts')
def crm_import_contacts(items: List[dict], current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    o = user.id
    now = _now_iso()
    inserted = 0
    updated = 0
    skipped = 0
    try:
        with _db() as c:
            for it in items:
                email = str(it.get("email") or "").strip().lower()
                if not email:
                    skipped += 1
                    continue
                first_name = it.get("first_name") or ""
                last_name = it.get("last_name") or ""
                phone = it.get("phone") or ""
                job_title = it.get("job_title") or ""
                company_id = it.get("company_id")
                source = it.get("source") or "import"
                status = it.get("status") or "lead"
                tags = it.get("tags") or ""
                notes = it.get("notes") or ""
                existing = c.execute("SELECT id FROM crm_contacts WHERE email = ? AND owner_id = ?", (email, o)).fetchone()
                if existing:
                    c.execute(
                        "UPDATE crm_contacts SET first_name=?, last_name=?, phone=?, job_title=?, company_id=?, source=?, status=?, tags=?, notes=?, updated_at=? WHERE id = ? AND owner_id = ?",
                        (first_name, last_name, phone, job_title, company_id, source, status, tags, notes, now, existing["id"], o),
                    )
                    updated += 1
                else:
                    cid = str(_uuid.uuid4())
                    c.execute(
                        "INSERT INTO crm_contacts (id,first_name,last_name,email,phone,job_title,company_id,source,status,tags,notes,owner_id,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (cid, first_name, last_name, email, phone, job_title, company_id, source, status, tags, notes, o, now, now),
                    )
                    inserted += 1
            c.commit()
        return {"ok": True, "inserted": inserted, "updated": updated, "skipped": skipped}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post('/api/crm/import/deals')
def crm_import_deals(items: List[dict], current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    o = user.id
    now = _now_iso()
    inserted = 0
    try:
        with _db() as c:
            for it in items:
                title = it.get("title") or it.get("name") or ""
                if not title:
                    continue
                did = str(_uuid.uuid4())
                amount = int(it.get("amount") or 0)
                stage = it.get("stage") or "prospect"
                prob = it.get("probability")
                if prob is None:
                    prob = _STAGE_PROBS.get(stage, 10)
                c.execute(
                    "INSERT INTO crm_deals (id,title,amount,currency,stage,probability,contact_id,company_id,expected_close_date,source,description,tags,owner_id,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (did, title, amount, it.get("currency") or "USD", stage, prob, it.get("contact_id"), it.get("company_id"), it.get("expected_close_date"), it.get("source") or "", it.get("description") or "", it.get("tags") or "", o, now, now),
                )
                inserted += 1
            c.commit()
        return {"ok": True, "inserted": inserted}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get('/api/crm/export/contacts')
def crm_export_contacts(current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            rows = c.execute("SELECT * FROM crm_contacts WHERE owner_id = ? ORDER BY created_at DESC", (user.id,)).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get('/api/crm/export/deals')
def crm_export_deals(current_user: tuple = Depends(get_crm_user)):
    user, _ = current_user
    try:
        with _db() as c:
            rows = c.execute("SELECT * FROM crm_deals WHERE owner_id = ? ORDER BY created_at DESC", (user.id,)).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
