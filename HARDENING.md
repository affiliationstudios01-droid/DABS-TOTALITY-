# Hardening changelog — Seven Sins Ops Engine

Pass applied November 4, 2026, in preparation for a first Render
deployment. Hardening only: nothing was deployed, no code was pushed
anywhere, and no account was changed. The standard applied is the
fail-closed one approved for the Totality OS v40 fixes (Nov 1, 2026)
and the Ops Console Spec hardening requirements. This closes audit
findings 3 (no authentication), 6 (/sync_status hardcodes "live"), and
8 (fragile Stripe signature check, no timestamp tolerance), plus the
fail-open webhook behavior the audit flagged.

## Fix 1 — Webhook signatures fail closed (`webhooks.py`)

- Before: when `STRIPE_WEBHOOK_SECRET` / `SHOPIFY_WEBHOOK_SECRET` was
  unset, signature verification was skipped entirely and unsigned
  payloads were processed.
- Now: the secrets are read from the environment at request time. If a
  provider's secret is unset, that provider's webhook endpoint returns
  **503** and processes nothing. An invalid signature returns **401**
  (Stripe previously returned 400).
- Stripe verification was rewritten: the `Stripe-Signature` header is
  parsed by key (any number of `v1` entries), and the timestamp is
  checked against a **5-minute tolerance** (Stripe's own default), so
  stale/replayed deliveries are rejected. The old positional parsing
  bug is gone. No existing check was weakened.
- Shopify's scheme carries no timestamp, so no tolerance applies there;
  its HMAC check is unchanged apart from failing closed.

## Fix 2 — Bearer-token auth on operator surfaces (`auth.py`, `main.py`)

- New `auth.py` provides a `require_admin_token` dependency, wired onto
  the `/api` router and the `/cmd` router in `main.py`.
- Token comes from the `ADMIN_API_TOKEN` environment variable, compared
  in constant time. Unset -> protected endpoints return **503** (fail
  closed). Missing or wrong token -> **401**.
- Webhooks are NOT behind this token (they keep their provider
  signature auth, Fix 1), and `/` stays public as the health check.

## Fix 3 — Honest `/sync_status` (`commands.py`)

- Before: counted rows and returned a hardcoded `"status": "live"`.
- Now: it runs a real `SELECT 1` against the database and reports
  `database_reachable` true/false, plus which webhook secrets are
  configured — `webhook_secrets_configured` with the env var NAMES
  (`STRIPE_WEBHOOK_SECRET`, `SHOPIFY_WEBHOOK_SECRET`) mapped to
  booleans, never values. The event counts are included only when the
  database actually answered. The word "live" is no longer asserted.

## Verification — November 4, 2026

- `python -m py_compile` passes on every touched file
  (`main.py`, `webhooks.py`, `commands.py`, `auth.py`, plus the
  untouched `sins.py`, `models.py`, `database.py`).
- Boot-tested locally (project venv, uvicorn) against a throwaway
  SQLite database with generated test-only secrets; the test database
  and all test files were deleted afterward. **16/16 checks passed:**
  - (a) A properly signed Stripe `payment_intent.succeeded` event for
    $68.00 processed exactly as in the Oct 25 test (fees $2.27, net
    $65.73); a properly signed Shopify `orders/paid` event also stored.
  - (b) Unsigned Stripe webhook -> 401; wrongly signed -> 401;
    validly signed but 1-hour-stale timestamp -> 401; unsigned Shopify
    webhook -> 401.
  - (c) `/api/greed` without a token -> 401; with a wrong token ->
    401; with the token -> 200. `/cmd/run` without a token -> 401.
  - (d) `/sync_status` returned `database_reachable: true` and both
    secrets reported configured by name, with real counts and no
    "live" claim.
  - Fail-closed extras: with `STRIPE_WEBHOOK_SECRET` unset, the Stripe
    webhook returned 503 and `/sync_status` reported that secret as
    not configured. With `ADMIN_API_TOKEN` unset, `/api` and `/cmd`
    returned 503 while a signed webhook still processed normally.

## Deploy-time notes (operator action still required)

- `render.yaml` declares both webhook secrets and `ADMIN_API_TOKEN`
  (`sync: false`). Enter all three in the Render dashboard before
  deployment; until configured, their protected routes fail closed.
- `RENDER_DEPLOY_CHECKLIST.md` pre-deploy items 2 (add auth) and the
  unsigned-payload half of item 3 are satisfied by this pass; item 1
  (roll the exposed Stripe key) and entering the real webhook secrets
  in Render remain Paul's steps at deploy time.

## Addendum — November 13, 2026: webhook dedup + deploy-file fixes
- New `webhook_events` table (models.py): provider-qualified unique event id + type.
  The marker is flushed in the same transaction as business records; failed
  processing rolls back both so a provider retry can succeed. Completed retries
  return `{"status": "duplicate"}` without writing another order or transaction.
  Stripe key = event id; Shopify key = `X-Shopify-Webhook-Id` header,
  falling back to `{topic}:{order_id}`.
- Local smoke test (throwaway SQLite, test-only secrets): signed Stripe
  $68.00 payment_intent.succeeded recorded (net 65.73, same as Nov 4);
  identical retry -> duplicate. Shopify orders/paid $110.00 stored;
  identical retry -> duplicate.
- render.yaml: `plan: free` added (an unset plan defaults to PAID on
  Render) and `ADMIN_API_TOKEN` declared with sync: false alongside the
  two webhook secrets.

## Addendum — December 30, 2026: merge follow-up
- Removed generated Python bytecode from version control and ignored future
  bytecode/virtual environments.
- Corrected malformed payload handling, fee summaries, and stale deployment
  instructions. See `CHECKLIST.md` for current verification and deployment
  items.
