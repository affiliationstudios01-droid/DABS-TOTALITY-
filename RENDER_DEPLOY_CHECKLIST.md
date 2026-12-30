# Render deploy checklist — Seven Sins Ops Engine

Status: NOT DEPLOYED. This checkout is a Git repository, but the current
branch has not been pushed for deployment. No deployment or secret changes
were made as part of this checklist.

## Order matters — do these before any deploy

1. **Roll the exposed Stripe secret key first** (Oct 25 paste, still
   unconfirmed). In Stripe itself: Developers → API keys → roll the key.
   Do not wire any new service to the old key.
2. **Set `ADMIN_API_TOKEN` in Render's dashboard.** `/api/*` and
   `/cmd/run` require this bearer token and return 503 until configured.
3. **Set webhook secrets in Render only** — `STRIPE_WEBHOOK_SECRET` and
   `SHOPIFY_WEBHOOK_SECRET`, entered in Render's dashboard, never in
   code or chat. Until they are set, webhook endpoints return 503 and
   process nothing.

## Deploy steps (Render route)

1. Select the intended GitHub repository and branch for Render. Confirm
   the branch contains this FastAPI app and the matching `render.yaml`;
   do not push or deploy until that destination is explicitly selected.
2. In Render: New → Blueprint, point at that repo. `render.yaml` in this
   folder defines the web service (Python, `uvicorn main:app`).
3. Fill in both webhook secrets and the admin token when Render prompts.
   Configure a durable `DATABASE_URL` before storing real business data.
4. Note the service URL, e.g. `https://seven-sins-ops-engine.onrender.com`
   (exact subdomain is assigned by Render at creation).

## Webhook URLs to register after the service is live

- Stripe: `<service-url>/webhooks/stripe`
  Events: `payment_intent.succeeded`, `checkout.session.completed`
- Shopify: `<service-url>/webhooks/shopify`
  Topic: `orders/paid`

## Known limits to carry into the first deploy

- Fees are hardcoded estimates (Stripe 2.9% + $0.30, Shopify 2%), not
  Stripe actuals. WRATH/SLOTH triggers are log-only; PRIDE is placeholder.
- With SQLite (the default, no DATABASE_URL), data lives on the service's
  ephemeral disk — it is fine for a smoke test, not a durable store.
  Postgres is the upgrade before real data matters.
- Check current Stripe volume and balance directly in the Stripe dashboard;
  any earlier balance snapshot is not a current deployment prerequisite.
- The service has not been deployed; verify its configured database and
  health endpoint in the chosen host before registering production webhooks.

## What this pack does NOT do

- It does not build the "chrome beta dashboard" or any MCP swarm layer
  from tonight's message. Those sit on top of a live backend, not before it.
- It does not deploy DABS-TOTALITY- or webhook-receiver: both checked
  Oct 25 evening have 0 open issues/PRs and are skeletons, so deploying
  them would deploy no business logic.
