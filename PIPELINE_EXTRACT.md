# Seven Sins Ops Engine — pipeline extract (text, not screenshots)

Paste-ready summary for handing context to another assistant. Sourced from the
9-page audit delivered 2026-10-25 and the staged engine code itself — not from
dashboard screenshots or generated mockups.

## What this is

A small FastAPI backend that listens for Stripe and Shopify webhooks, stores
orders and transactions, and reports them through seven named modules.
Staged locally at `~/workspace/projects/seven-sins-ops-engine/`.
It booted and passed a local smoke test with a synthetic $68 event.
It is NOT deployed anywhere, and it has no live data in it.

## The pipeline, in order

1. **Intake — webhooks**
   - `POST /webhooks/stripe`
     - `payment_intent.succeeded` → writes a Transaction (gross, fees, net).
     - `checkout.session.completed` → writes an Order (status: paid).
     - Any other event type → ignored.
   - `POST /webhooks/shopify`
     - `orders/paid` → writes both an Order and a Transaction.
     - Any other topic → ignored.
   - Signature check: HMAC is verified only when the matching secret
     environment variable is set. If the secret is unset, the check is
     skipped. That is a development convenience and a production hole.

2. **Storage — six tables (SQLite by default, Postgres via DATABASE_URL)**
   - orders, transactions, leads, competitor_signals, automation_logs,
     command_logs.

3. **Reporting — seven modules under `/api`**
   - WRATH (sales): counts orders / paid orders, conversion %. Its trigger
     returns canned text only — it creates no discount and sends nothing.
   - GREED (revenue): sums gross / fees / net, overall and by platform,
     plus daily profit for an optional date.
   - PRIDE (brand): placeholder. Returns "connect an API" text; its signal
     endpoint echoes input and stores nothing.
   - ENVY (competitors): stores competitor signals, returns the 20 most recent.
   - LUST (leads): stores leads, counts cold / warm / converted, converts by ID.
   - GLUTTONY (intake): returns row counts for all main tables (health check).
   - SLOTH (automation): lists automation logs. Its trigger returns canned
     text and writes a log entry claiming it happened.

4. **Commands — `POST /cmd/run`**
   - `/help`, `/calc_profit [date]`, `/revenue_summary`, `/lead_summary`,
     `/sync_status`, `/top_platform`. Every call, including unknown commands,
     is written to command_logs. Commands must start with `/`.
   - Interactive docs at `/docs` when the app is running.

## Limits that must travel with this summary

- **Fees are estimates, not actuals.** Stripe fees are hardcoded at
  2.9% + $0.30 and Shopify at a flat 2%. Every net figure is approximate
  until real fee data from Stripe balance transactions is used.
- **No authentication.** Anyone who can reach a deployed URL could read
  `/api/*` and post data or run `/cmd/run`.
- **No deployment, no live webhooks registered.** The README's Replit URLs
  are placeholders; nothing points Stripe or Shopify at a live endpoint.
- **No secrets in this upload set.** The audit found zero live keys in the
  10 uploaded files (only `rk_live_`/`whsec_` placeholders in a dashboard
  template). This does NOT undo the separate 2026-10-25 paste of a live
  Stripe secret key — that key still needs rolling inside Stripe itself.
- **Ground truth it sits against:** Stripe account PLAYAZ BALL verified
  real and active 2026-10-25 at $0.00 balance and $0.00 gross volume;
  Playaz Ball Shopify store frozen on Bill #511630504.

## What is NOT a pipeline document

- No versioned "V1–V3 pipeline" document was found on file in the engine
  project. If another assistant cites one, ask it for the file — it is not
  in the staged project, the audit, or the launch package.
- The Master Nexus HTML and the Stripe Tracker HTML are static dashboard
  mockups with demo figures, not pipeline code.
- The Meta AI snapshot (MHTML) is a browser shell only; its embedded
  artifact content did not come through.

## Sources on file

- Audit PDF: `~/workspace/user/files/Seven_Sins_Ops_Engine___Audit__Extract___Transcription_2_jbv6.pdf` (9 pages, 2026-10-25)
- Engine code: `~/workspace/projects/seven-sins-ops-engine/` — `webhooks.py`, `sins.py`, `commands.py`, `models.py`, `main.py` (added by Lux; the upload lacked `main.py` and `database.py`), `README.md`, `RENDER_DEPLOY_CHECKLIST.md` (deploy pack, no secrets, nothing deployed)
