import base64
import asyncio
import hashlib
import hmac
import json
import time
import unittest
from datetime import datetime
from unittest.mock import patch

from fastapi import HTTPException
from starlette.requests import Request
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from auth import require_admin_token
from database import Base
from models import Transaction, WebhookEvent
from commands import CommandRequest, run_command
from webhooks import (
    STRIPE_TIMESTAMP_TOLERANCE_SECONDS,
    already_seen,
    parse_amount,
    parse_json_object,
    stripe_webhook,
    verify_shopify_signature,
    verify_stripe_signature,
)


def signed_stripe_request(event, secret):
    payload = json.dumps(event, separators=(",", ":")).encode()
    timestamp = int(time.time())
    signature = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()

    async def receive():
        return {"type": "http.request", "body": payload, "more_body": False}

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/stripe",
        "raw_path": b"/stripe",
        "query_string": b"",
        "headers": [(b"stripe-signature", f"t={timestamp},v1={signature}".encode())],
        "client": ("127.0.0.1", 1234),
        "server": ("test", 80),
    }
    return Request(scope, receive)


class WebhookHelpersTests(unittest.TestCase):
    def test_stripe_signature_accepts_current_and_rejects_stale_or_invalid(self):
        secret = "test-secret"
        timestamp = int(time.time())
        payload = b'{"id":"evt_test","type":"unknown"}'
        signed = hmac.new(
            secret.encode(),
            f"{timestamp}.".encode() + payload,
            hashlib.sha256,
        ).hexdigest()

        self.assertTrue(verify_stripe_signature(
            payload, f"t={timestamp},v1={signed}", secret
        ))
        self.assertFalse(verify_stripe_signature(payload, f"t={timestamp},v1=bad", secret))
        stale = timestamp - STRIPE_TIMESTAMP_TOLERANCE_SECONDS - 1
        stale_sig = hmac.new(
            secret.encode(), f"{stale}.".encode() + payload, hashlib.sha256
        ).hexdigest()
        self.assertFalse(verify_stripe_signature(payload, f"t={stale},v1={stale_sig}", secret))

    def test_shopify_signature_rejects_malformed_base64(self):
        payload = b'{"id":123}'
        digest = hmac.new(b"test-secret", payload, hashlib.sha256).digest()
        signature = base64.b64encode(digest).decode()

        self.assertTrue(verify_shopify_signature(payload, signature, "test-secret"))
        self.assertFalse(verify_shopify_signature(payload, "not base64!", "test-secret"))

    def test_amount_parsing_is_exact_and_rejects_invalid_values(self):
        self.assertEqual(str(parse_amount(6800, cents=True)), "68.00")
        self.assertEqual(str(parse_amount("110.00")), "110.00")
        for value in ("NaN", "-1", "invalid", True):
            with self.subTest(value=value), self.assertRaises(HTTPException):
                parse_amount(value)

    def test_admin_auth_fails_closed(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(HTTPException) as missing_config:
                require_admin_token("Bearer supplied")
            self.assertEqual(missing_config.exception.status_code, 503)

        with patch.dict("os.environ", {"ADMIN_API_TOKEN": "expected"}):
            with self.assertRaises(HTTPException) as invalid_token:
                require_admin_token("Bearer wrong")
            self.assertEqual(invalid_token.exception.status_code, 401)
            require_admin_token("Bearer expected")

    def test_json_payload_must_be_an_object(self):
        self.assertEqual(parse_json_object(b'{"id":"evt_test"}'), {"id": "evt_test"})
        for payload in (b"{", b"[]"):
            with self.subTest(payload=payload), self.assertRaises(HTTPException):
                parse_json_object(payload)

    def test_dedup_marker_shares_transaction_with_business_data(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        db = sessionmaker(bind=engine)()
        try:
            self.assertFalse(already_seen(db, "stripe", "evt_1", "payment_intent.succeeded"))
            db.add(Transaction(provider="stripe", gross=10, fees=1, net=9, reference="pi_1"))
            db.rollback()

            self.assertEqual(db.query(WebhookEvent).count(), 0)
            self.assertEqual(db.query(Transaction).count(), 0)
            self.assertFalse(already_seen(db, "stripe", "evt_1", "payment_intent.succeeded"))
            db.commit()
            self.assertTrue(already_seen(db, "stripe", "evt_1", "payment_intent.succeeded"))
            self.assertFalse(already_seen(db, "shopify", "evt_1", "orders/paid"))
        finally:
            db.close()
            engine.dispose()

    def test_stripe_webhook_is_idempotent_end_to_end(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        db = sessionmaker(bind=engine)()
        event = {
            "id": "evt_test",
            "type": "payment_intent.succeeded",
            "data": {"object": {"id": "pi_test", "amount_received": 6800}},
        }
        try:
            with patch.dict("os.environ", {"STRIPE_WEBHOOK_SECRET": "test-secret"}):
                result = asyncio.run(stripe_webhook(
                    signed_stripe_request(event, "test-secret"), db
                ))
                duplicate = asyncio.run(stripe_webhook(
                    signed_stripe_request(event, "test-secret"), db
                ))
            self.assertEqual(result["status"], "recorded")
            self.assertEqual(result["net"], 65.73)
            self.assertEqual(duplicate["status"], "duplicate")
            self.assertEqual(db.query(Transaction).count(), 1)
            self.assertEqual(db.query(WebhookEvent).count(), 1)
        finally:
            db.close()
            engine.dispose()

    def test_profit_command_uses_recorded_fees_and_validates_dates(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        db = sessionmaker(bind=engine)()
        try:
            db.add(Transaction(
                provider="stripe",
                gross=10,
                fees=0.75,
                net=9.25,
                reference="pi_1",
                created_at=datetime(2026, 12, 30, 12),
            ))
            db.commit()
            result = run_command(CommandRequest(command="/calc_profit"), db)
            self.assertEqual(result["fees"], 0.75)
            self.assertEqual(
                run_command(CommandRequest(command="/calc_profit not-a-date"), db),
                {"error": "Date must use YYYY-MM-DD format"},
            )
        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
