# ⚔️ Seven Deadly Sins — Ops Engine

A modular FastAPI revenue + automation system. Each sin = a business function.

---

## 🚀 Setup in Replit

1. Drop all files into your Replit project
2. Set Secrets (Replit sidebar → Secrets):
   - `STRIPE_WEBHOOK_SECRET` — from Stripe Dashboard → Webhooks
   - `SHOPIFY_WEBHOOK_SECRET` — from Shopify → Notifications → Webhooks
   - `DATABASE_URL` — leave empty for SQLite, or add Postgres URL
3. Hit **Run** — the DB auto-creates on first launch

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

Visit `/docs` in your browser — full Swagger UI auto-generated.

---

## 🔁 Upgrade Path

1. Swap SQLite → Postgres: set `DATABASE_URL` secret
2. Add Celery + Redis for async webhook processing
3. Add `/api/pride` analytics (Google/Instagram API)
4. Build a React dashboard consuming these endpoints
