import base64
import os
import time
import hmac
import hashlib
import json
from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.orm import Session
from database import get_db
from models import Order, Transaction, WebhookEvent
from sqlalchemy.exc import IntegrityError

router = APIRouter()


def already_seen(db: Session, provider: str, event_id: str, event_type: str) -> bool:
    """Record a webhook delivery; return True if it is a duplicate.

    The unique event_id row is committed BEFORE the event is processed,
    so a provider retry of the same delivery is answered as a duplicate
    instead of writing a second Order/Transaction.
    """
    if not event_id:
        return False
    db.add(WebhookEvent(provider=provider, event_id=event_id, event_type=event_type))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return True
    return False

# Secrets are read at request time (not cached at import) so configuration
# changes and status reporting always reflect the live environment.
def stripe_webhook_secret() -> str:
    return os.getenv("STRIPE_WEBHOOK_SECRET", "")


def shopify_webhook_secret() -> str:
    return os.getenv("SHOPIFY_WEBHOOK_SECRET", "")


# ─── STRIPE ──────────────────────────────────────────────────────────────────

STRIPE_TIMESTAMP_TOLERANCE_SECONDS = 300  # 5 minutes, Stripe's own default


def verify_stripe_signature(payload: bytes, sig_header: str, secret: str) -> bool:
    """Validate a Stripe webhook signature, including timestamp tolerance.

    Fail closed: an empty secret, a missing/malformed header, or a timestamp
    outside the 5-minute tolerance never validates.
    """
    if not secret or not sig_header:
        return False
    timestamp = None
    signatures = []
    for part in sig_header.split(","):
        key, _, value = part.strip().partition("=")
        if key == "t":
            timestamp = value
        elif key == "v1":
            signatures.append(value)
    if timestamp is None or not signatures:
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > STRIPE_TIMESTAMP_TOLERANCE_SECONDS:
        return False  # stale timestamp — possible replay
    signed_payload = f"{timestamp}.".encode() + payload
    expected = hmac.new(secret.encode(), signed_payload, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, sig) for sig in signatures)


@router.post("/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    secret = stripe_webhook_secret()
    if not secret:
        raise HTTPException(status_code=503, detail="Stripe webhook secret not configured")

    payload    = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    if not verify_stripe_signature(payload, sig_header, secret):
        raise HTTPException(status_code=401, detail="Invalid Stripe signature")

    event = json.loads(payload)
    event_type = event.get("type")

    if already_seen(db, "stripe", event.get("id"), event_type):
        return {"status": "duplicate", "event": event.get("id")}

    if event_type == "payment_intent.succeeded":
        data   = event["data"]["object"]
        amount = data.get("amount_received", 0) / 100  # cents → dollars
        ref    = data.get("id")

        txn = Transaction(
            provider  = "stripe",
            gross     = amount,
            fees      = round(amount * 0.029 + 0.30, 2),  # Stripe standard rate
            net       = round(amount - (amount * 0.029 + 0.30), 2),
            reference = ref
        )
        db.add(txn)
        db.commit()
        return {"status": "recorded", "net": float(txn.net), "reference": ref}

    if event_type == "checkout.session.completed":
        data = event["data"]["object"]
        order = Order(
            external_id = data.get("id"),
            platform    = "stripe",
            total       = data.get("amount_total", 0) / 100,
            status      = "paid",
            source_sin  = "greed"
        )
        db.add(order)
        db.commit()
        return {"status": "order_stored", "id": order.external_id}

    return {"status": "ignored", "type": event_type}


# ─── SHOPIFY ─────────────────────────────────────────────────────────────────

def verify_shopify_signature(payload: bytes, hmac_header: str, secret: str) -> bool:
    # Shopify's scheme signs the raw body only — it carries no timestamp, so
    # there is no timestamp tolerance to check. Fail closed on empty values.
    if not secret or not hmac_header:
        return False
    digest = hmac.new(secret.encode(), payload, hashlib.sha256).digest()
    computed = base64.b64encode(digest).decode()
    return hmac.compare_digest(computed, hmac_header)


@router.post("/shopify")
async def shopify_webhook(request: Request, db: Session = Depends(get_db)):
    secret = shopify_webhook_secret()
    if not secret:
        raise HTTPException(status_code=503, detail="Shopify webhook secret not configured")

    payload     = await request.body()
    hmac_header = request.headers.get("X-Shopify-Hmac-SHA256", "")
    topic       = request.headers.get("X-Shopify-Topic", "unknown")

    if not verify_shopify_signature(payload, hmac_header, secret):
        raise HTTPException(status_code=401, detail="Invalid Shopify signature")

    data = json.loads(payload)

    shopify_event_id = request.headers.get("X-Shopify-Webhook-Id") or f"{topic}:{data.get('id')}"
    if already_seen(db, "shopify", shopify_event_id, topic):
        return {"status": "duplicate", "event": shopify_event_id}

    if topic == "orders/paid":
        order = Order(
            external_id = str(data.get("id")),
            platform    = "shopify",
            total       = float(data.get("total_price", 0)),
            status      = "paid",
            source_sin  = "greed"
        )
        db.add(order)

        txn = Transaction(
            provider  = "shopify",
            gross     = float(data.get("total_price", 0)),
            fees      = round(float(data.get("total_price", 0)) * 0.02, 2),
            net       = round(float(data.get("total_price", 0)) * 0.98, 2),
            reference = str(data.get("id"))
        )
        db.add(txn)
        db.commit()
        return {"status": "stored", "order_id": order.external_id, "total": float(order.total)}

    return {"status": "ignored", "topic": topic}
