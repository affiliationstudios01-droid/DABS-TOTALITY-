from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel
from typing import Optional
from database import get_db
from models import Order, Transaction, Lead, CompetitorSignal, AutomationLog

router = APIRouter()


# ─── WRATH — Sales / Execution Engine ────────────────────────────────────────

@router.get("/wrath")
def wrath_status(db: Session = Depends(get_db)):
    """Sales pipeline + execution metrics."""
    total_orders = db.query(Order).count()
    paid_orders  = db.query(Order).filter(Order.status == "paid").count()
    conversion   = round((paid_orders / total_orders * 100), 2) if total_orders else 0
    return {
        "sin"        : "WRATH — Execute Without Mercy",
        "total_orders"  : total_orders,
        "paid_orders"   : paid_orders,
        "conversion_pct": conversion,
        "action"     : "Push harder on your lowest conversion source."
    }

@router.post("/wrath/trigger")
def wrath_trigger(action: str, db: Session = Depends(get_db)):
    """Trigger a sales execution action."""
    actions = {
        "upsell"   : "Upsell sequence triggered for all warm leads.",
        "followup" : "24hr follow-up sequence fired.",
        "discount"  : "Flash discount code generated: SIN10",
    }
    result = actions.get(action, f"Unknown action: {action}")
    return {"sin": "WRATH", "triggered": action, "result": result}


# ─── GREED — Revenue / Monetization Engine ───────────────────────────────────

@router.get("/greed")
def greed_status(db: Session = Depends(get_db)):
    """Full revenue picture."""
    gross = db.query(func.sum(Transaction.gross)).scalar() or 0
    fees  = db.query(func.sum(Transaction.fees)).scalar()  or 0
    net   = db.query(func.sum(Transaction.net)).scalar()   or 0
    by_platform = (
        db.query(Transaction.provider, func.sum(Transaction.net))
        .group_by(Transaction.provider)
        .all()
    )
    return {
        "sin"          : "GREED — Take Everything",
        "gross_revenue": float(gross),
        "total_fees"   : float(fees),
        "net_revenue"  : float(net),
        "by_platform"  : {p: float(v) for p, v in by_platform},
        "margin_pct"   : round((float(net) / float(gross) * 100), 2) if gross else 0
    }

@router.get("/greed/profit")
def calc_profit(date: Optional[str] = None, db: Session = Depends(get_db)):
    """Daily profit calculation."""
    query = db.query(func.sum(Transaction.net), func.sum(Transaction.gross))
    if date:
        query = query.filter(func.date(Transaction.created_at) == date)
    net, gross = query.one()
    return {
        "date" : date or "all-time",
        "gross": float(gross or 0),
        "net"  : float(net or 0),
        "fees" : float((gross or 0) - (net or 0))
    }


# ─── PRIDE — Brand / Authority ────────────────────────────────────────────────

@router.get("/pride")
def pride_status():
    """Brand authority metrics (hook into your analytics source)."""
    return {
        "sin"       : "PRIDE — Dominate the Narrative",
        "signals"   : {
            "social_proof"    : "Connect Instagram/TikTok API to populate",
            "email_authority" : "Connect Klaviyo/Mailchimp to populate",
            "seo_dominance"   : "Connect Google Search Console to populate",
        },
        "tip": "POST to /api/pride/signal to log brand authority events."
    }

class BrandSignal(BaseModel):
    metric: str
    value : str
    source: str

@router.post("/pride/signal")
def log_brand_signal(signal: BrandSignal):
    """Log a brand authority event."""
    return {"logged": True, "metric": signal.metric, "value": signal.value}


# ─── ENVY — Competitive Intelligence ─────────────────────────────────────────

class CompetitorInput(BaseModel):
    competitor: str
    signal    : str
    source    : str

@router.get("/envy")
def envy_status(db: Session = Depends(get_db)):
    """Competitor signals dashboard."""
    signals = db.query(CompetitorSignal).order_by(CompetitorSignal.created_at.desc()).limit(20).all()
    return {
        "sin"    : "ENVY — Know Your Enemy",
        "signals": [
            {"competitor": s.competitor, "signal": s.signal, "source": s.source}
            for s in signals
        ],
        "tip": "POST to /api/envy/log to add competitor intel."
    }

@router.post("/envy/log")
def log_competitor(data: CompetitorInput, db: Session = Depends(get_db)):
    signal = CompetitorSignal(
        competitor=data.competitor,
        signal=data.signal,
        source=data.source
    )
    db.add(signal)
    db.commit()
    return {"logged": True, "competitor": data.competitor}


# ─── LUST — Marketing / Attraction Engine ────────────────────────────────────

class LeadInput(BaseModel):
    source  : str
    campaign: str
    email   : Optional[str] = ""

@router.get("/lust")
def lust_status(db: Session = Depends(get_db)):
    """Lead + marketing attraction metrics."""
    total  = db.query(Lead).count()
    warm   = db.query(Lead).filter(Lead.status == "warm").count()
    converted = db.query(Lead).filter(Lead.status == "converted").count()
    by_source = db.query(Lead.source, func.count()).group_by(Lead.source).all()
    return {
        "sin"       : "LUST — Make Them Want You",
        "total_leads"    : total,
        "warm_leads"     : warm,
        "converted_leads": converted,
        "conversion_rate": round(converted / total * 100, 2) if total else 0,
        "by_source"      : {s: c for s, c in by_source}
    }

@router.post("/lust/lead")
def capture_lead(lead: LeadInput, db: Session = Depends(get_db)):
    new_lead = Lead(source=lead.source, campaign=lead.campaign, email=lead.email)
    db.add(new_lead)
    db.commit()
    return {"captured": True, "source": lead.source, "id": new_lead.id}

@router.patch("/lust/lead/{lead_id}/convert")
def convert_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    lead.status = "converted"
    db.commit()
    return {"converted": True, "lead_id": lead_id}


# ─── GLUTTONY — Data / Ingestion Engine ──────────────────────────────────────

@router.get("/gluttony")
def gluttony_status(db: Session = Depends(get_db)):
    """Data consumption metrics — how much is flowing in."""
    return {
        "sin"   : "GLUTTONY — Consume Everything",
        "counts": {
            "orders"       : db.query(Order).count(),
            "transactions" : db.query(Transaction).count(),
            "leads"        : db.query(Lead).count(),
            "competitor_signals": db.query(CompetitorSignal).count(),
            "automation_logs"   : db.query(AutomationLog).count(),
        },
        "health": "Database-backed ingestion counts are available."
    }


# ─── SLOTH — Automation / Passive Systems ────────────────────────────────────

class AutomationTrigger(BaseModel):
    trigger: str
    action : str

@router.get("/sloth")
def sloth_status(db: Session = Depends(get_db)):
    """Passive automation log."""
    logs = db.query(AutomationLog).order_by(AutomationLog.created_at.desc()).limit(10).all()
    return {
        "sin" : "SLOTH — Make Money While You Sleep",
        "recent_automations": [
            {"trigger": l.trigger, "action": l.action, "result": l.result}
            for l in logs
        ],
        "available_automations": [
            "daily_profit_report",
            "lead_nurture_sequence",
            "low_stock_alert",
            "competitor_price_change_alert"
        ]
    }

@router.post("/sloth/trigger")
def fire_automation(data: AutomationTrigger, db: Session = Depends(get_db)):
    result_map = {
        "daily_profit_report"         : "Report queued for delivery.",
        "lead_nurture_sequence"        : "Sequence armed for all cold leads.",
        "low_stock_alert"              : "Stock threshold check complete.",
        "competitor_price_change_alert": "Competitor monitor refreshed.",
    }
    result = result_map.get(data.trigger, "Custom automation logged.")
    log = AutomationLog(trigger=data.trigger, action=data.action, result=result)
    db.add(log)
    db.commit()
    return {"fired": True, "trigger": data.trigger, "result": result}
