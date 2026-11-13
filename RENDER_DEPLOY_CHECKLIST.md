# Render deploy checklist — Seven Sins Ops Engine (draft, Oct 25, 2026)

Status: PREPARED ONLY. Nothing has been deployed, no repo has been pushed,
and no secret has been entered anywhere.

## Order matters — do these before any deploy

1. **Roll the exposed Stripe secret key first** (Oct 25 paste, still
   unconfirmed). In Stripe itself: Developers → API keys → roll the key.
   Do not wire any new service to the old key.
2. **Add authentication to `/api` and `/cmd/run`** (or accept, eyes open,
   that those endpoints will be public on a Render web service). The
   engine as staged has no auth on them, and `/docs` is public too.
3. **Set webhook secrets in Render only** — `STRIPE_WEBHOOK_SECRET` and
   `SHOPIFY_WEBHOOK_SECRET`, entered in Render's dashboard, never in
   code or chat. Until they are set, the webhook endpoints accept
   unsigned payloads.

## Deploy steps (Render route)

1. Push this folder to a GitHub repo Render can pull (the staged folder
   is not a git repo yet, and Render cannot deploy from this workspace).
   Do NOT push to DABS-TOTALITY- or webhook-receiver without deciding
   that first — both are empty/fork skeletons, not this engine.
2. In Render: New → Blueprint, point at that repo. `render.yaml` in this
   folder defines the web service (Python, `uvicorn main:app`).
3. Fill in the two webhook secrets when Render prompts for them.
4. Note the service URL, e.g. `https://seven-sins-ops-engine.onrender.com`
   (exact subdomain is assigned by Render at creation).

## Webhook URLs to register after the service is live

- Stripe: `<service-url>/webhooks/stripe`
  Events: `payment_intent.succeeded`, `checkout.session.completed`
- Shopify: `<service-url>/webhooks/shopify`
  Event: Order payment

## Known limits to carry into the first deploy

- Fees are hardcoded estimates (Stripe 2.9% + $0.30, Shopify 2%), not
  Stripe actuals. WRATH/SLOTH triggers are log-only; PRIDE is placeholder.
- With SQLite (the default, no DATABASE_URL), data lives on the service's
  ephemeral disk — it is fine for a smoke test, not a durable store.
  Postgres is the upgrade before real data matters.
- Stripe ground truth is $0.00 volume/balance, so a live engine will
  show near-empty data until the first real sale.
- Alternative route, no repo push needed: the README's Replit route
  (drop files in, set the same two secrets, hit Run).

## What this pack does NOT do

- It does not build the "chrome beta dashboard" or any MCP swarm layer
  from tonight's message. Those sit on top of a live backend, not before it.
- It does not deploy DABS-TOTALITY- or webhook-receiver: both checked
  Oct 25 evening have 0 open issues/PRs and are skeletons, so deploying
  them would deploy no business logic.
