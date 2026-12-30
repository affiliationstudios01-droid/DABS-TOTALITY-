# Change-set checklist

## Code and configuration

- [x] Remove accidentally committed Python bytecode and ignore generated Python artifacts.
- [x] Keep webhook deduplication markers in the same transaction as processed records so failed processing can be retried.
- [x] Scope webhook event identifiers by provider.
- [x] Return client errors for malformed webhook JSON and missing required event identifiers/data.
- [x] Reject malformed Shopify signature encoding without raising an internal server error.
- [x] Validate command input and date syntax before querying.
- [x] Report recorded fees instead of deriving them from gross and net totals.
- [x] Avoid claiming all ingestion pipes are active based on database counters alone.
- [x] Add focused regression tests for authentication, signature and payload validation, amount parsing, fees, and transactional deduplication.

## Verification

- [x] Run `python -m unittest discover -s tests -v`.
- [x] Run `python -m compileall -q main.py auth.py commands.py database.py models.py sins.py webhooks.py tests`.
- [x] Import the FastAPI app against a temporary SQLite database and verify `/health` is registered.
- [ ] Run the TypeScript project build; `pnpm` and the local `tsc` dependency are unavailable in this environment.

## Operational follow-through

- [ ] Set `ADMIN_API_TOKEN`, `STRIPE_WEBHOOK_SECRET`, `SHOPIFY_WEBHOOK_SECRET`, and a durable `DATABASE_URL` in the hosting secret store before public deployment.
- [ ] Confirm provider fee calculations against settlement records; current webhook fee rates are estimates, not provider-reported fees.
- [ ] Replace or clearly keep WRATH/SLOTH log-only behavior and PRIDE placeholder behavior before describing those integrations as operational.
- [ ] Confirm the Supabase migration is applied with a server-side role and add explicit least-privilege policies before exposing these tables through client roles.
- [ ] Deploy only after selecting the intended host and confirming persistent storage and webhook URLs.
