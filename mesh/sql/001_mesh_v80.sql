-- mesh/sql/001_mesh_v80.sql
-- Input-mesh v80 schema, adapted from the user's v80 build spec.
-- Postgres 14+. VARCHAR lengths are deliberate: they are the contract
-- boundary for every external platform payload we accept.
--
-- Apply with:  pnpm mesh:sql
-- (DATABASE_URL must point at the target Postgres — on Render, the
-- seven-sins-db instance. Its connection string lives in the secret
-- store, never in this repo.)

CREATE TABLE IF NOT EXISTS mesh_connector (
    id           VARCHAR(64)  PRIMARY KEY,          -- e.g. 'shopify.store'
    display_name VARCHAR(128) NOT NULL,
    platform     VARCHAR(32)  NOT NULL,             -- shopify | grok | vercel | ...
    category     VARCHAR(32)  NOT NULL,             -- commerce | ai | content | social
    direction    VARCHAR(16)  NOT NULL,             -- inbound|outbound|bidirectional
    auth_kind    VARCHAR(32)  NOT NULL,             -- oauth2|api_key|hmac|webhook
    secret_ref   VARCHAR(128) NOT NULL,             -- pointer ONLY, never the secret
    status       VARCHAR(16)  NOT NULL DEFAULT 'pending',
    release_tag  VARCHAR(8)   NOT NULL DEFAULT 'v1',
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT connector_status_chk
        CHECK (status IN ('pending','active','paused','error','retired')),
    CONSTRAINT connector_direction_chk
        CHECK (direction IN ('inbound','outbound','bidirectional'))
);

-- Interval table is the automation source of truth: schedulers read it,
-- never hardcode a cron string.
CREATE TABLE IF NOT EXISTS sync_interval (
    connector_id VARCHAR(64) PRIMARY KEY
                 REFERENCES mesh_connector(id) ON DELETE CASCADE,
    cron_expr    VARCHAR(64) NOT NULL,              -- standard 5-field crontab
    batch_size   INTEGER     NOT NULL DEFAULT 100  CHECK (batch_size BETWEEN 1 AND 5000),
    max_attempts SMALLINT    NOT NULL DEFAULT 5    CHECK (max_attempts BETWEEN 1 AND 20),
    backoff_secs INTEGER     NOT NULL DEFAULT 30   CHECK (backoff_secs > 0),
    enabled      BOOLEAN     NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS sync_batch (
    batch_id     BIGSERIAL PRIMARY KEY,
    connector_id VARCHAR(64) NOT NULL REFERENCES mesh_connector(id),
    state        VARCHAR(16) NOT NULL DEFAULT 'queued',
    cursor_in    VARCHAR(256),                      -- platform page/since token
    cursor_out   VARCHAR(256),
    records      INTEGER     NOT NULL DEFAULT 0,
    attempt      SMALLINT    NOT NULL DEFAULT 0,
    started_at   TIMESTAMPTZ,
    finished_at  TIMESTAMPTZ,
    error        TEXT,
    CONSTRAINT batch_state_chk
        CHECK (state IN ('queued','running','done','failed','skipped'))
);

CREATE INDEX IF NOT EXISTS sync_batch_conn_state_idx
    ON sync_batch (connector_id, state, started_at DESC);

-- Idempotency boundary for the whole mesh: a replayed delivery is a no-op.
CREATE TABLE IF NOT EXISTS input_mesh_event (
    event_id     UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    batch_id     BIGINT      REFERENCES sync_batch(batch_id) ON DELETE SET NULL,
    connector_id VARCHAR(64) NOT NULL,
    dedupe_key   VARCHAR(128) NOT NULL,             -- platform id, or sha256(payload)
    payload      JSONB       NOT NULL,
    received_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (connector_id, dedupe_key)
);

-- 45-layer narrative registry (9 arcs x 5 depths, weights sum to 1.0000).
-- Seeded from src/mesh/narrative.ts — keep the two in sync.
CREATE TABLE IF NOT EXISTS narrative_layer (
    layer_no    SMALLINT    PRIMARY KEY CHECK (layer_no BETWEEN 1 AND 45),
    arc         VARCHAR(32) NOT NULL,
    depth       VARCHAR(16) NOT NULL,
    name        VARCHAR(64) NOT NULL,
    weight      NUMERIC(5,4) NOT NULL CHECK (weight > 0),
    release_tag VARCHAR(8)  NOT NULL DEFAULT 'v80'
);

-- Connector calibration and interval seed. This sync is intentionally
-- idempotent and keeps every real credential behind its secret_ref pointer.
INSERT INTO mesh_connector
    (id, display_name, platform, category, direction, auth_kind, secret_ref, status)
VALUES
    ('shopify.store', 'Shopify Storefront (xix123-70.myshopify.com)', 'shopify', 'commerce', 'bidirectional', 'hmac', 'vault://mesh/shopify/webhook', 'pending'),
    ('shopify.api', 'Shopify Admin API', 'shopify', 'commerce', 'outbound', 'oauth2', 'vault://mesh/shopify/admin_token', 'pending'),
    ('vercel.mesh', 'Vercel Deployments', 'vercel', 'content', 'inbound', 'api_key', 'vault://mesh/vercel/token', 'pending'),
    ('wordpress.affiliation', 'Affiliation Studios WP', 'wordpress', 'content', 'outbound', 'api_key', 'vault://mesh/wordpress/app_password', 'pending'),
    ('wix.site', 'Wix Site (Affiliation Studios)', 'wix', 'content', 'outbound', 'oauth2', 'vault://mesh/wix/oauth', 'pending'),
    ('jetpack.wp', 'Jetpack Stats', 'jetpack', 'content', 'inbound', 'oauth2', 'vault://mesh/jetpack/oauth', 'pending'),
    ('discord.ops', 'Ops Discord', 'discord', 'social', 'outbound', 'webhook', 'vault://mesh/discord/ops_webhook', 'pending'),
    ('twitch.stream', 'Twitch EventSub', 'twitch', 'social', 'inbound', 'oauth2', 'vault://mesh/twitch/oauth', 'pending'),
    ('capcut.assets', 'CapCut Asset Library', 'capcut', 'content', 'inbound', 'api_key', 'vault://mesh/capcut/token', 'pending'),
    ('grok.signal', 'Grok Signal Feed', 'grok', 'ai', 'bidirectional', 'api_key', 'vault://mesh/grok/api_key', 'pending'),
    ('grokpi.analytics', 'GrokPI Analytics', 'grokpi', 'ai', 'outbound', 'api_key', 'vault://mesh/grokpi/api_key', 'pending'),
    ('claude.review', 'Claude Review Queue', 'claude', 'ai', 'outbound', 'api_key', 'vault://mesh/anthropic/api_key', 'pending'),
    ('genspark.agent', 'Genspark Agent Bridge', 'genspark', 'ai', 'bidirectional', 'api_key', 'vault://mesh/genspark/api_key', 'pending')
ON CONFLICT (id) DO UPDATE SET
    display_name = EXCLUDED.display_name,
    platform = EXCLUDED.platform,
    category = EXCLUDED.category,
    direction = EXCLUDED.direction,
    auth_kind = EXCLUDED.auth_kind,
    secret_ref = EXCLUDED.secret_ref;

INSERT INTO sync_interval (connector_id, cron_expr, batch_size)
VALUES
    ('shopify.store', '*/2 * * * *', 200),
    ('shopify.api', '*/15 * * * *', 250),
    ('vercel.mesh', '*/10 * * * *', 50),
    ('wordpress.affiliation', '0 */6 * * *', 25),
    ('wix.site', '0 */6 * * *', 25),
    ('jetpack.wp', '0 * * * *', 100),
    ('discord.ops', '* * * * *', 25),
    ('twitch.stream', '*/5 * * * *', 100),
    ('capcut.assets', '0 */12 * * *', 20),
    ('grok.signal', '*/30 * * * *', 50),
    ('grokpi.analytics', '0 */4 * * *', 100),
    ('claude.review', '*/20 * * * *', 25),
    ('genspark.agent', '*/30 * * * *', 25)
ON CONFLICT (connector_id) DO UPDATE SET
    cron_expr = EXCLUDED.cron_expr,
    batch_size = EXCLUDED.batch_size;

WITH narrative_seed(layer_no, arc, depth, name, weight) AS (VALUES
    (1, 'Pride', 'surface', 'pride.surface', 0.0222),
    (2, 'Pride', 'motion', 'pride.motion', 0.0200),
    (3, 'Pride', 'tension', 'pride.tension', 0.0321),
    (4, 'Pride', 'turn', 'pride.turn', 0.0244),
    (5, 'Pride', 'seal', 'pride.seal', 0.0133),
    (6, 'Greed', 'surface', 'greed.surface', 0.0222),
    (7, 'Greed', 'motion', 'greed.motion', 0.0200),
    (8, 'Greed', 'tension', 'greed.tension', 0.0311),
    (9, 'Greed', 'turn', 'greed.turn', 0.0244),
    (10, 'Greed', 'seal', 'greed.seal', 0.0133),
    (11, 'Wrath', 'surface', 'wrath.surface', 0.0222),
    (12, 'Wrath', 'motion', 'wrath.motion', 0.0200),
    (13, 'Wrath', 'tension', 'wrath.tension', 0.0311),
    (14, 'Wrath', 'turn', 'wrath.turn', 0.0244),
    (15, 'Wrath', 'seal', 'wrath.seal', 0.0133),
    (16, 'Sloth', 'surface', 'sloth.surface', 0.0222),
    (17, 'Sloth', 'motion', 'sloth.motion', 0.0200),
    (18, 'Sloth', 'tension', 'sloth.tension', 0.0311),
    (19, 'Sloth', 'turn', 'sloth.turn', 0.0244),
    (20, 'Sloth', 'seal', 'sloth.seal', 0.0133),
    (21, 'Trace', 'surface', 'trace.surface', 0.0222),
    (22, 'Trace', 'motion', 'trace.motion', 0.0200),
    (23, 'Trace', 'tension', 'trace.tension', 0.0311),
    (24, 'Trace', 'turn', 'trace.turn', 0.0244),
    (25, 'Trace', 'seal', 'trace.seal', 0.0133),
    (26, 'Reconcile', 'surface', 'reconcile.surface', 0.0222),
    (27, 'Reconcile', 'motion', 'reconcile.motion', 0.0200),
    (28, 'Reconcile', 'tension', 'reconcile.tension', 0.0311),
    (29, 'Reconcile', 'turn', 'reconcile.turn', 0.0244),
    (30, 'Reconcile', 'seal', 'reconcile.seal', 0.0133),
    (31, 'Settle', 'surface', 'settle.surface', 0.0222),
    (32, 'Settle', 'motion', 'settle.motion', 0.0200),
    (33, 'Settle', 'tension', 'settle.tension', 0.0311),
    (34, 'Settle', 'turn', 'settle.turn', 0.0244),
    (35, 'Settle', 'seal', 'settle.seal', 0.0133),
    (36, 'Reserve', 'surface', 'reserve.surface', 0.0222),
    (37, 'Reserve', 'motion', 'reserve.motion', 0.0200),
    (38, 'Reserve', 'tension', 'reserve.tension', 0.0311),
    (39, 'Reserve', 'turn', 'reserve.turn', 0.0244),
    (40, 'Reserve', 'seal', 'reserve.seal', 0.0133),
    (41, 'Seal', 'surface', 'seal.surface', 0.0222),
    (42, 'Seal', 'motion', 'seal.motion', 0.0200),
    (43, 'Seal', 'tension', 'seal.tension', 0.0311),
    (44, 'Seal', 'turn', 'seal.turn', 0.0244),
    (45, 'Seal', 'seal', 'seal.seal', 0.0133)
)
INSERT INTO narrative_layer (layer_no, arc, depth, name, weight, release_tag)
SELECT layer_no, arc, depth, name, weight, 'v80'
FROM narrative_seed
ON CONFLICT (layer_no) DO UPDATE SET
    arc = EXCLUDED.arc,
    depth = EXCLUDED.depth,
    name = EXCLUDED.name,
    weight = EXCLUDED.weight,
    release_tag = EXCLUDED.release_tag;
