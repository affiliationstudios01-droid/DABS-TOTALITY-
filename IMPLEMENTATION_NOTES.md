# Implementation Notes — added by Lux, Oct 25, 2026

## What was uploaded vs. what was missing
The upload contained: `models.py`, `sins.py`, `commands.py`, `webhooks.py`,
`__init__.py`, `README.md`, `requirements.txt`, plus two frontend HTML files
(`frontend/stripe-tracker-os-hybrid.html`, `frontend/master-nexus.html`).

Two files every module depends on were **not** in the upload:
- `database.py` — supplies `Base` and `get_db` (imported by all modules)
- `main.py` — the FastAPI entrypoint that mounts the routers

Both were written by Lux (standard FastAPI/SQLAlchemy boilerplate matching
the README's documented routes) so the project boots as uploaded + glue.

## Verified locally (Oct 25, 2026)
- All four uploaded Python modules pass syntax checks.
- Dependencies install cleanly from `requirements.txt` into `.venv`.
- Server boots (`uvicorn main:app`); root map, `/api/wrath`, `/api/greed`,
  `/api/gluttony`, and `POST /cmd/run` all respond.
- End-to-end loop proven with a synthetic Stripe event
  (`payment_intent.succeeded`, $68.00): the webhook recorded it and
  `/api/greed` + `/revenue_summary` reflected gross $68.00 / net $65.73.
  The test database was deleted afterward — no test data remains.

## Run it
```bash
cd seven-sins-ops-engine
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn main:app --reload   # docs at /docs
```

## Before any real deployment
1. Set `STRIPE_WEBHOOK_SECRET` and `SHOPIFY_WEBHOOK_SECRET` in the host's
   secret store — never in code, never pasted into chat. Without them the
   webhook endpoints accept unsigned payloads (dev behavior).
2. The API and `/cmd/run` endpoints have **no authentication** — do not
   expose them publicly until auth is added.
3. Fees are estimates hardcoded in `webhooks.py` (Stripe 2.9% + $0.30,
   Shopify 2%), not actuals from Stripe balance transactions.
4. No deployment has been made: not on Replit, Render, or Vercel.
   Deploying is a separate step, on Paul's go.
