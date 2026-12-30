# ⚔️ Seven Deadly Sins — Ops Engine

A modular FastAPI revenue + automation system. Each sin = a business function.

---

## 🚀 Setup

1. Install the Python dependencies with `pip install -r requirements.txt`.
2. Set these environment variables in your host's secret store:
   - `STRIPE_WEBHOOK_SECRET` — from Stripe Dashboard → Webhooks
   - `SHOPIFY_WEBHOOK_SECRET` — from Shopify → Notifications → Webhooks
   - `ADMIN_API_TOKEN` — required for `/api/*` and `/cmd/run`
   - `DATABASE_URL` — leave empty for SQLite, or add Postgres URL
3. Start the service with `uvicorn main:app --host 0.0.0.0 --port $PORT`.

Operator routes fail closed with HTTP 503 until `ADMIN_API_TOKEN` is configured. SQLite is suitable for local development only; use persistent PostgreSQL storage for a real deployment.

---

## 📡 Webhook Setup

### Stripe
Dashboard → Developers → Webhooks → Add endpoint:
- URL: `https://your-replit-url/webhooks/stripe`
- Events: `payment_intent.succeeded`, `checkout.session.completed`

### Shopify
Admin → Settings → Notifications → Webhooks:
- URL: `https://your-replit-url/webhooks/shopify`
- Event: `Order payment`

---

## ⚔️ The Seven Sins

| Sin      | Endpoint       | Function                    |
|----------|----------------|-----------------------------|
| WRATH    | /api/wrath     | Sales execution + triggers  |
| GREED    | /api/greed     | Revenue + profit metrics    |
| PRIDE    | /api/pride     | Brand authority signals     |
| ENVY     | /api/envy      | Competitor intelligence     |
| LUST     | /api/lust      | Lead capture + conversion   |
| GLUTTONY | /api/gluttony  | Data ingestion health       |
| SLOTH    | /api/sloth     | Automation + passive ops    |

---

## ⚙️ Command Layer

POST to `/cmd/run` with:
```json
{ "command": "/calc_profit 2026-05-11" }
```

Available commands:
- `/help`
- `/calc_profit [date]`
- `/revenue_summary`
- `/lead_summary`
- `/sync_status`
- `/top_platform`

---

## 📖 Interactive Docs

Visit `/docs` in your browser — full Swagger UI auto-generated. Operator routes require an `Authorization: Bearer <ADMIN_API_TOKEN>` header.

---

## 🔁 Upgrade Path

1. Swap SQLite → Postgres: set `DATABASE_URL` secret
2. Add Celery + Redis for async webhook processing
3. Add `/api/pride` analytics (Google/Instagram API)
4. Build a React dashboard consuming these endpoints
