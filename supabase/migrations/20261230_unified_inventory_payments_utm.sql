create extension if not exists pgcrypto;

do $$
begin
  create type public.entity_scope as enum (
    'CCY_COMMERCIAL',
    'PCP_NONPROFIT',
    'OPS_CONSOLE'
  );
exception
  when duplicate_object then null;
end;
$$;

create table if not exists public.inventory_items (
  id uuid primary key default gen_random_uuid(),
  redis_idempotency_key text not null,
  sku text not null,
  brand text not null,
  capsule text,
  entity_scope public.entity_scope not null,
  available_qty integer not null default 0 check (available_qty >= 0),
  reserved_qty integer not null default 0 check (reserved_qty >= 0),
  reorder_point integer not null default 0 check (reorder_point >= 0),
  accio_lead_time_days integer,
  shopify_product_id text,
  shopify_variant_id text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint inventory_items_scope_sku_unique unique (entity_scope, sku),
  constraint inventory_items_redis_key_unique unique (redis_idempotency_key)
);

create table if not exists public.payment_events (
  id uuid primary key default gen_random_uuid(),
  redis_idempotency_key text not null,
  idempotency_key text not null,
  provider text not null check (
    provider in ('shopify', 'stripe', 'relopay', 'digistore24', 'paypal')
  ),
  provider_event_id text not null,
  entity_scope public.entity_scope not null check (
    entity_scope in ('CCY_COMMERCIAL', 'PCP_NONPROFIT')
  ),
  inventory_item_id uuid references public.inventory_items(id),
  sku text,
  status text not null check (status in ('paid', 'refunded', 'disputed', 'pending')),
  signature_verified boolean not null default false,
  amount_cents bigint not null,
  fee_cents bigint not null default 0 check (fee_cents >= 0),
  net_cents bigint not null,
  currency text not null default 'USD',
  raw_payload jsonb not null default '{}'::jsonb,
  occurred_at timestamptz not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint payment_events_idempotency_unique unique (idempotency_key),
  constraint payment_events_redis_key_unique unique (redis_idempotency_key),
  constraint payment_events_provider_event_unique unique (provider, provider_event_id),
  constraint payment_events_paid_amount_check check (
    (status = 'paid' and amount_cents >= 0)
    or (status in ('refunded', 'disputed') and amount_cents <= 0)
    or status = 'pending'
  ),
  constraint payment_events_net_check check (net_cents = amount_cents - fee_cents)
);

create table if not exists public.utm_attributions (
  id uuid primary key default gen_random_uuid(),
  redis_idempotency_key text,
  payment_event_id uuid references public.payment_events(id) on delete set null,
  inventory_item_id uuid references public.inventory_items(id) on delete set null,
  entity_scope public.entity_scope not null check (
    entity_scope in ('CCY_COMMERCIAL', 'PCP_NONPROFIT')
  ),
  distinct_id text,
  utm_source text,
  utm_medium text,
  utm_campaign text,
  utm_content text,
  utm_term text,
  landing_path text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  constraint utm_attributions_target_check check (
    payment_event_id is not null or inventory_item_id is not null
  ),
  constraint utm_attributions_redis_key_unique unique (redis_idempotency_key)
);

create index if not exists payment_events_occurred_scope_idx
  on public.payment_events (occurred_at, entity_scope);

create index if not exists payment_events_signature_scope_idx
  on public.payment_events (signature_verified, entity_scope)
  where signature_verified = false;

create index if not exists payment_events_provider_status_idx
  on public.payment_events (provider, status);

create index if not exists inventory_items_scope_brand_idx
  on public.inventory_items (entity_scope, brand);

create index if not exists utm_attributions_payment_idx
  on public.utm_attributions (payment_event_id);

create index if not exists utm_attributions_campaign_idx
  on public.utm_attributions (utm_campaign);

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists inventory_items_set_updated_at on public.inventory_items;
create trigger inventory_items_set_updated_at
before update on public.inventory_items
for each row execute function public.set_updated_at();

drop trigger if exists payment_events_set_updated_at on public.payment_events;
create trigger payment_events_set_updated_at
before update on public.payment_events
for each row execute function public.set_updated_at();

alter table public.inventory_items enable row level security;
alter table public.payment_events enable row level security;
alter table public.utm_attributions enable row level security;
