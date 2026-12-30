# Seven Sins Ops Engine — pipeline extract, EXPANDED edition (2026-10-28)

Paste-ready summary for handing context to another assistant. Expanded from
the original extract (2026-10-27) with the full endpoint reference, the data
model column by column, the exact fee math, the signature-verification
details, and the deploy pack — all read directly from the staged code on
2026-10-28, not from dashboard screenshots or generated mockups.
The original `PIPELINE_EXTRACT.md` is unchanged.

## What this is

A small FastAPI backend that listens for Stripe and Shopify webhooks, stores
orders and transactions, and reports them through seven named modules.
Staged locally at `~/workspace/projects/seven-sins-ops-engine/`.
It booted and passed a local smoke test with a synthetic $68 event.
It is NOT deployed anywhere, and it has no live data in it.

Stack, exactly as pinned in `requirements.txt`: FastAPI 0.111.0,
uvicorn 0.29.0, SQLAlchemy 2.0.30, Pydantic 2.7.1, python-multipart 0.0.9.
Entrypoint `main.py` creates the tables on boot and mounts three routers:
`/webhooks`, `/api`, `/cmd`. Interactive docs at `/docs` while running;
`GET /` returns a JSON map of every endpoint.

## The pipeline, in order

1. **Intake — webhooks** (`webhooks.py`)
   - `POST /webhooks/stripe`
     - `payment_intent.succeeded` → writes a Transaction (gross, fees, net);
       responds `{"status": "recorded", "net": ..., "reference": ...}`.
     - `checkout.session.completed` → writes an Order (status: paid,
       source_sin: "greed"); responds `{"status": "order_stored", ...}`.
     - Any other event type → `{"status": "ignored"}`, nothing stored.
     - Invalid signature (when the secret is set) → HTTP 400.
   - `POST /webhooks/shopify`
     - Topic `orders/paid` → writes BOTH an Order and a Transaction;
       responds `{"status": "stored", ...}`.
     - Any other topic → `{"status": "ignored", "topic": ...}`.
     - Invalid HMAC (when the secret is set) → HTTP 401.
   - **Signature checks.** Stripe: hand-rolled HMAC-SHA256 over
     `"<timestamp>.<raw payload>"`, compared with `hmac.compare_digest`.
     It parses only the first two fields of the `Stripe-Signature` header
     and applies NO timestamp tolerance window, so replayed old events are
     not rejected on age. Shopify: base64-encoded HMAC-SHA256 of the raw
     body, compared with `hmac.compare_digest`. Both checks are SKIPPED
     when the matching secret env var is unset — a development convenience
     and a production hole.
   - **No idempotency / dedup.** Nothing stops a retried webhook from being
     processed twice. Transactions have no unique constraint on
     `reference`, so a redelivered `payment_intent.succeeded` inserts a
     second Transaction and double-counts revenue. Orders are safer only by
     accident: `orders.external_id` is unique, so a duplicate checkout
     event would fail on insert rather than double-store. Any production
     use needs an event-ID dedup table first (carried in Spec 1, Phase 4,
     of the 2026-10-25 build specs).

2. **Storage — six tables (SQLite by default, Postgres via DATABASE_URL)**
   (`models.py`; SQLite file `./sins.db` when `DATABASE_URL` is unset)
   - `orders` — id; external_id (unique, indexed); platform
     ("shopify"|"stripe"); total Numeric(10,2); status (default "pending");
     source_sin; created_at.
   - `transactions` — id; provider ("stripe"|"shopify"); gross; fees
     (default 0); net; reference (NOT unique); created_at. All money
     columns Numeric(10,2).
   - `leads` — id; source; campaign; email; status
     ("cold"|"warm"|"converted", default "cold"); created_at.
   - `competitor_signals` — id; competitor; signal (free text); source;
     created_at.
   - `automation_logs` — id; trigger; action; result (free text);
     created_at.
   - `command_logs` — id; command; params (JSON text); result (JSON text);
     created_at. Audit trail for every `/cmd/run` call.

3. **Fee math — estimates, hardcoded in `webhooks.py`**
   - Stripe events: fee = gross × 0.029 + $0.30; net = gross − fee.
   - Shopify orders: fee = total × 0.02 (flat); net = total × 0.98.
   - Worked example (the smoke test): a $68.00 Stripe payment → fee $2.27,
     net $65.73. These are NOT Stripe actuals; real fees come from Stripe
     balance transactions, which this code never reads.

4. **Reporting — the seven modules under `/api`** (`sins.py`)
   - **WRATH (sales)** — `GET /api/wrath`: total orders, paid orders,
     conversion %. `POST /api/wrath/trigger?action=...`: three canned
     strings only — "upsell", "followup", "discount" (the discount text
     claims a code "SIN10" was generated; no code is created anywhere and
     nothing is sent). Unknown actions echo back as unknown.
   - **GREED (revenue)** — `GET /api/greed`: sums of gross/fees/net,
     net by platform, margin %. `GET /api/greed/profit?date=YYYY-MM-DD`:
     gross/net/fees for one day, or all-time without a date.
   - **PRIDE (brand)** — `GET /api/pride`: static placeholder naming three
     unconnected sources (Instagram/TikTok API, Klaviyo/Mailchimp, Google
     Search Console). `POST /api/pride/signal` accepts
     {metric, value, source}, echoes it back with `"logged": true`, and
     stores NOTHING.
   - **ENVY (competitors)** — `POST /api/envy/log` {competitor, signal,
     source} stores a signal. `GET /api/envy`: the 20 most recent.
   - **LUST (leads)** — `POST /api/lust/lead` {source, campaign, email?}
     stores a lead as "cold". `GET /api/lust`: totals, warm, converted,
     conversion rate, counts by source. `PATCH /api/lust/lead/{id}/convert`
     sets a lead to "converted" (404 if the ID doesn't exist). Note:
     nothing in the code ever sets a lead to "warm".
   - **GLUTTONY (intake)** — `GET /api/gluttony`: row counts for orders,
     transactions, leads, competitor_signals, automation_logs, plus a
     hardcoded `"health": "All ingestion pipes active."` — that string is
     returned regardless of actual state.
   - **SLOTH (automation)** — `GET /api/sloth`: the 10 most recent
     automation logs + a static list of four "available" automations
     (daily_profit_report, lead_nurture_sequence, low_stock_alert,
     competitor_price_change_alert). `POST /api/sloth/trigger`
     {trigger, action}: returns a canned result string per trigger (a
     generic "Custom automation logged." for anything else) and writes an
     automation_logs row CLAIMING it happened. No automation actually runs.

5. **Commands — `POST /cmd/run`** (`commands.py`)
   Body: `{"command": "/name [args]"}`. Commands must start with `/`
   (anything else gets an error telling you so). Every call — known,
   unknown, or malformed — is written to `command_logs` with its params
   and result.
   - `/help` — the command registry.
   - `/calc_profit [YYYY-MM-DD]` — gross/net/fees for a day or all-time
     (same math as `/api/greed/profit`).
   - `/revenue_summary` — total net + net by platform.
   - `/lead_summary` — total leads, converted, conversion %, by source.
   - `/sync_status` — counts of Stripe transactions and Shopify orders,
     plus a hardcoded `"status": "live"` that is returned even if both
     counts are zero and no webhook has ever arrived.
   - `/top_platform` — provider with the highest net, or "No transactions
     yet." when the table is empty.

## Configuration — the only three environment variables

- `DATABASE_URL` — unset → SQLite `./sins.db`; set → that database
  (Postgres per the README).
- `STRIPE_WEBHOOK_SECRET` — unset → Stripe signature check skipped.
- `SHOPIFY_WEBHOOK_SECRET` — unset → Shopify HMAC check skipped.
No other configuration exists. There is no auth setting, because there is
no authentication anywhere in the app.

## File inventory (staged project, as of 2026-10-28)

Uploaded by Paul 2026-10-25:
- `models.py`, `sins.py`, `commands.py`, `webhooks.py`, `__init__.py` —
  the engine code.
- `README.md`, `requirements.txt`.
- `frontend/master-nexus.html`, `frontend/stripe-tracker-os-hybrid.html` —
  static dashboard mockups with demo figures; not connected to the API.

Written by Lux to complete or package the set:
- `database.py`, `main.py` — the upload lacked both; standard
  FastAPI/SQLAlchemy glue matching the README's routes.
- `IMPLEMENTATION_NOTES.md` — what was missing, what was verified.
- `render.yaml`, `RENDER_DEPLOY_CHECKLIST.md` — Render deploy pack
  (2026-10-25), no secrets, nothing deployed.
- `PIPELINE_EXTRACT.md` (2026-10-27) and this expanded edition.

## Run it / deploy it

Local run (verified 2026-10-25):
`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`,
then `.venv/bin/uvicorn main:app --reload` — docs at `/docs`.
**Smoke test record:** a synthetic Stripe `payment_intent.succeeded`
event for $68.00 was posted to the webhook; `/api/greed` and
`/revenue_summary` then showed gross $68.00 / fee $2.27 / net $65.73.
The test database was deleted afterward — no test data remains.

Deploy routes (both prepared, neither executed):
- **Render:** folder must first be pushed to a GitHub repo Render can pull
  (it is not a git repo yet). `render.yaml` defines the web service;
  the two webhook secrets are entered in Render's dashboard only
  (`sync: false`). Checklist order is strict: (1) roll the exposed Stripe
  secret key, (2) add auth to `/api` + `/cmd/run` or knowingly accept
  public endpoints, (3) set webhook secrets. After go-live, register
  `<service-url>/webhooks/stripe` in Stripe (events:
  `payment_intent.succeeded`, `checkout.session.completed`) and
  `<service-url>/webhooks/shopify` in Shopify (event: Order payment).
- **Replit (README's original route):** drop the files in, set the same
  secrets in Replit's secret store, hit Run.
- SQLite caveat: on a host with an ephemeral disk, the default SQLite
  database does not survive restarts. Postgres via `DATABASE_URL` is the
  upgrade before real data matters.

## Limits that must travel with this summary

- **Fees are estimates, not actuals.** Stripe fees are hardcoded at
  2.9% + $0.30 and Shopify at a flat 2%. Every net figure is approximate
  until real fee data from Stripe balance transactions is used.
- **No authentication.** Anyone who can reach a deployed URL could read
  `/api/*`, post leads/signals, and run `/cmd/run`. `/docs` is public too.
- **No idempotency.** Retried webhooks double-count (see Intake).
- **Canned and hardcoded behavior.** WRATH and SLOTH triggers only return
  text (SLOTH also logs the claim); PRIDE stores nothing; GLUTTONY's
  health string and `/sync_status`'s "live" are hardcoded; LUST never
  produces "warm" leads.
- **No deployment, no live webhooks registered.** The README's Replit URLs
  are placeholders; nothing points Stripe or Shopify at a live endpoint.
- **No secrets in this upload set.** The audit found zero live keys in the
  10 uploaded files (only `rk_live_`/`whsec_` placeholders in a dashboard
  template). This does NOT undo the separate 2026-10-25 paste of a live
  Stripe secret key — that key still needs rolling inside Stripe itself.
- **Ground truth it sits against:** Stripe account PLAYAZ BALL verified
  real and active 2026-10-25 at $0.00 balance and $0.00 gross volume;
  Playaz Ball Shopify store frozen on Bill #511630504; neither store is
  live, so a deployed engine would sit near-empty until the first real
  sale.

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
- Original extract: `~/workspace/projects/seven-sins-ops-engine/PIPELINE_EXTRACT.md` (2026-10-27)
- Engine code: `~/workspace/projects/seven-sins-ops-engine/` — `webhooks.py`,
  `sins.py`, `commands.py`, `models.py`, `database.py` and `main.py`
  (the last two added by Lux; the upload lacked them), `README.md`,
  `IMPLEMENTATION_NOTES.md`, `render.yaml`, `RENDER_DEPLOY_CHECKLIST.md`
