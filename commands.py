import json
import os
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func, text
from database import get_db
from models import Order, Transaction, Lead, CommandLog

router = APIRouter()

COMMAND_REGISTRY = {
    "calc_profit"       : "Calculate net profit. Usage: /calc_profit [date YYYY-MM-DD]",
    "sync_status"       : "Check webhook sync status.",
    "lead_summary"      : "Summarise lead pipeline.",
    "revenue_summary"   : "Full revenue breakdown.",
    "top_platform"      : "Which platform is making the most money.",
    "help"              : "List all commands.",
}


class CommandRequest(BaseModel):
    command: str   # e.g. "/calc_profit 2026-05-11"


def _log(db, command, params, result):
    db.add(CommandLog(command=command, params=json.dumps(params), result=json.dumps(result)))
    db.commit()


@router.post("/run")
def run_command(req: CommandRequest, db: Session = Depends(get_db)):
    raw = req.command.strip()

    if not raw.startswith("/"):
        return {"error": "Commands must start with /  — try /help"}

    parts  = raw[1:].split()
    action = parts[0]
    args   = parts[1:]

    # ── /help ──────────────────────────────────────────────────────────────
    if action == "help":
        result = {"commands": COMMAND_REGISTRY}
        _log(db, action, args, result)
        return result

    # ── /calc_profit [date] ────────────────────────────────────────────────
    if action == "calc_profit":
        date = args[0] if args else None
        q = db.query(func.sum(Transaction.gross), func.sum(Transaction.net))
        if date:
            q = q.filter(func.date(Transaction.created_at) == date)
        gross, net = q.one()
        result = {
            "date" : date or "all-time",
            "gross": float(gross or 0),
            "net"  : float(net or 0),
            "fees" : float((gross or 0) - (net or 0))
        }
        _log(db, action, args, result)
        return result

    # ── /revenue_summary ───────────────────────────────────────────────────
    if action == "revenue_summary":
        by_platform = db.query(
            Transaction.provider, func.sum(Transaction.net)
        ).group_by(Transaction.provider).all()
        result = {
            "total_net"  : float(db.query(func.sum(Transaction.net)).scalar() or 0),
            "by_platform": {p: float(v) for p, v in by_platform}
        }
        _log(db, action, args, result)
        return result

    # ── /lead_summary ──────────────────────────────────────────────────────
    if action == "lead_summary":
        total     = db.query(Lead).count()
        converted = db.query(Lead).filter(Lead.status == "converted").count()
        by_source = db.query(Lead.source, func.count()).group_by(Lead.source).all()
        result = {
            "total"       : total,
            "converted"   : converted,
            "cvr_pct"     : round(converted / total * 100, 2) if total else 0,
            "by_source"   : {s: c for s, c in by_source}
        }
        _log(db, action, args, result)
        return result

    # ── /sync_status ───────────────────────────────────────────────────────
    if action == "sync_status":
        # Honest status: report only what can be checked right now — whether
        # the database answers a trivial query, and which provider webhook
        # secrets are configured (env var NAMES only, never values). There
        # is no hardcoded "live": if the DB does not answer, say so, and the
        # event counts (which need the DB) are omitted rather than invented.
        db_reachable = True
        try:
            db.execute(text("SELECT 1"))
        except Exception:
            db_reachable = False
        result = {
            "database_reachable": db_reachable,
            "webhook_secrets_configured": {
                "STRIPE_WEBHOOK_SECRET" : bool(os.getenv("STRIPE_WEBHOOK_SECRET")),
                "SHOPIFY_WEBHOOK_SECRET": bool(os.getenv("SHOPIFY_WEBHOOK_SECRET")),
            },
        }
        if db_reachable:
            result["stripe_events"]  = db.query(Transaction).filter(Transaction.provider == "stripe").count()
            result["shopify_orders"] = db.query(Order).filter(Order.platform == "shopify").count()
            _log(db, action, args, result)
        return result

    # ── /top_platform ──────────────────────────────────────────────────────
    if action == "top_platform":
        rows = db.query(
            Transaction.provider, func.sum(Transaction.net)
        ).group_by(Transaction.provider).order_by(func.sum(Transaction.net).desc()).all()
        if not rows:
            result = {"top": None, "message": "No transactions yet."}
        else:
            top_provider, top_net = rows[0]
            result = {"top_platform": top_provider, "net_revenue": float(top_net)}
        _log(db, action, args, result)
        return result

    # ── Unknown ────────────────────────────────────────────────────────────
    result = {"error": f"Unknown command: /{action}", "tip": "Try /help"}
    _log(db, action, args, result)
    return result
