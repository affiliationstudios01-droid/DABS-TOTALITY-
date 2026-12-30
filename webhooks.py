import base64
import os
import time
import hmac
import hashlib
import json
import binascii
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.orm import Session
from database import get_db
from models import Order, Transaction, WebhookEvent
from sqlalchemy.exc import IntegrityError

router = APIRouter()

CENT = Decimal("0.01")


def parse_amount(value, *, cents: bool = False) -> Decimal:
    if isinstance(value, bool) or (cents and not isinstance(value, int)):
        raise HTTPException(status_code=400, detail="Webhook amount is invalid")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise HTTPException(status_code=400, detail="Webhook amount is invalid")
    if not amount.is_finite() or amount < 0:
        raise HTTPException(status_code=400, detail="Webhook amount is invalid")
    if cents:
        amount /= 100
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def estimated_fee(amount: Decimal, percentage: str, fixed: str = "0") -> Decimal:
    return (amount * Decimal(percentage) + Decimal(fixed)).quantize(
        CENT, rounding=ROUND_HALF_UP
    )


def already_seen(db: Session, provider: str, event_id: str, event_type: str) -> bool:
    """Record a webhook delivery; return True if it is a duplicate.

    The provider-qualified event id is flushed in the same transaction as
    the event's business records. A failed handler therefore leaves no
    deduplication marker and can safely be retried by the provider.
    """
    if not event_id:
        return False
    db.add(WebhookEvent(
        provider=provider,
        event_id=f"{provider}:{event_id}",
        event_type=event_type,
    ))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return True
    return False


def parse_json_object(payload: bytes) -> dict:
    try:
        data = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail="Webhook body must be valid JSON") from exc
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Webhook body must be a JSON object")
    return data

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

    event = parse_json_object(payload)
    event_type = event.get("type")
    event_id = event.get("id")
    if not isinstance(event_type, str) or not event_type or not isinstance(event_id, str) or not event_id:
        raise HTTPException(status_code=400, detail="Stripe event id and type are required")

    if already_seen(db, "stripe", event_id, event_type):
        return {"status": "duplicate", "event": event_id}

    if event_type == "payment_intent.succeeded":
        data = event.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("object"), dict):
            db.rollback()
            raise HTTPException(status_code=400, detail="Stripe event object is missing")
        data = data["object"]
        amount = parse_amount(data.get("amount_received", 0), cents=True)
        ref    = data.get("id")
        if not ref:
            db.rollback()
            raise HTTPException(status_code=400, detail="Stripe payment reference is missing")

        fees = estimated_fee(amount, "0.029", "0.30")
        txn = Transaction(
            provider  = "stripe",
            gross     = amount,
            fees      = fees,
            net       = amount - fees,
            reference = ref
        )
        db.add(txn)
        db.commit()
        return {"status": "recorded", "net": float(txn.net), "reference": ref}

    if event_type == "checkout.session.completed":
        data = event.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("object"), dict):
            db.rollback()
            raise HTTPException(status_code=400, detail="Stripe event object is missing")
        data = data["object"]
        if not data.get("id"):
            db.rollback()
            raise HTTPException(status_code=400, detail="Stripe checkout session id is missing")
        order = Order(
            external_id = data.get("id"),
            platform    = "stripe",
            total       = parse_amount(data.get("amount_total", 0), cents=True),
            status      = "paid",
            source_sin  = "greed"
        )
        db.add(order)
        db.commit()
        return {"status": "order_stored", "id": order.external_id}

    db.commit()
    return {"status": "ignored", "type": event_type}


# ─── SHOPIFY ─────────────────────────────────────────────────────────────────

def verify_shopify_signature(payload: bytes, hmac_header: str, secret: str) -> bool:
    # Shopify's scheme signs the raw body only — it carries no timestamp, so
    # there is no timestamp tolerance to check. Fail closed on empty values.
    if not secret or not hmac_header:
        return False
    try:
        supplied = base64.b64decode(hmac_header, validate=True)
    except (ValueError, binascii.Error):
        return False
    digest = hmac.new(secret.encode(), payload, hashlib.sha256).digest()
    return hmac.compare_digest(digest, supplied)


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

    data = parse_json_object(payload)

    shopify_event_id = request.headers.get("X-Shopify-Webhook-Id")
    if not shopify_event_id and data.get("id") is not None:
        shopify_event_id = f"{topic}:{data['id']}"
    if not shopify_event_id:
        raise HTTPException(status_code=400, detail="Shopify webhook id or resource id is required")
    if already_seen(db, "shopify", shopify_event_id, topic):
        return {"status": "duplicate", "event": shopify_event_id}

    if topic == "orders/paid":
        if data.get("id") is None:
            db.rollback()
            raise HTTPException(status_code=400, detail="Shopify order id is required")
        total = parse_amount(data.get("total_price", "0"))
        fees = estimated_fee(total, "0.02")
        order = Order(
            external_id = str(data.get("id")),
            platform    = "shopify",
            total       = total,
            status      = "paid",
            source_sin  = "greed"
        )
        db.add(order)

        txn = Transaction(
            provider  = "shopify",
            gross     = total,
            fees      = fees,
            net       = total - fees,
            reference = str(data.get("id"))
        )
        db.add(txn)
        db.commit()
        return {"status": "stored", "order_id": order.external_id, "total": float(order.total)}

    db.commit()
    return {"status": "ignored", "topic": topic}
