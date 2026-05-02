-- Financial Protection Score™ — Supabase Schema
-- Run this in Supabase SQL editor

-- Enable pgvector for RAG embeddings
create extension if not exists vector;

-- ─── Users ───────────────────────────────────────────────────────────────────
create table users (
  id uuid primary key default gen_random_uuid(),
  email text unique not null,
  created_at timestamptz default now(),
  updated_at timestamptz default now(),
  -- Profile from quiz
  life_stage text,            -- single|married_no_kids|has_kids|single_parent|empty_nester
  annual_income_band text,    -- under_40k|40k_75k|75k_150k|150k_300k|300k_plus
  state text,                 -- US state for carrier eligibility
  -- Plaid linkage
  plaid_access_token text,
  plaid_item_id text
);

-- ─── Protection Scores ───────────────────────────────────────────────────────
create table protection_scores (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references users(id) on delete cascade,
  score integer not null check (score between 0 and 850),
  -- Dimension breakdown
  life_insurance_pts integer default 0,
  mortgage_debt_pts integer default 0,
  retirement_pts integer default 0,
  estate_planning_pts integer default 0,
  life_stage_pts integer default 0,
  -- Gap flags
  gaps jsonb default '[]',         -- [{"type":"life_insurance","severity":"critical","label":"..."}]
  quiz_answers jsonb default '{}', -- raw quiz answers for audit
  trigger text default 'quiz',     -- quiz|plaid_event|manual|document_upload
  created_at timestamptz default now()
);

create index idx_protection_scores_user on protection_scores(user_id);
create index idx_protection_scores_created on protection_scores(created_at desc);

-- ─── Recommendations ─────────────────────────────────────────────────────────
create table recommendations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references users(id) on delete cascade,
  score_id uuid references protection_scores(id),
  product_type text not null,      -- term_life|iul|401k_rollover|will_trust|final_expense
  carrier text,
  headline text,
  body text,
  cta_label text,
  cta_url text,
  estimated_commission_usd integer, -- in cents
  rank integer,                    -- 1=top recommendation
  status text default 'active',    -- active|clicked|converted|dismissed
  -- Compliance fields
  disclaimer text not null,
  agent_rationale text,            -- why the agent picked this
  created_at timestamptz default now(),
  clicked_at timestamptz,
  converted_at timestamptz
);

create index idx_recommendations_user on recommendations(user_id);

-- ─── Audit Log (Compliance) ───────────────────────────────────────────────────
-- Every AI agent output is immutably logged here
create table audit_log (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references users(id),
  agent_name text not null,        -- score_agent|recommendation_agent|compliance_agent|...
  input_hash text,                 -- sha256 of input for tamper detection
  output jsonb not null,           -- full agent output
  model text,                      -- claude-sonnet-4-6
  tokens_used integer,
  latency_ms integer,
  disclaimer_injected boolean default false,
  created_at timestamptz default now()
);

create index idx_audit_log_user on audit_log(user_id);
create index idx_audit_log_agent on audit_log(agent_name);
create index idx_audit_log_created on audit_log(created_at desc);

-- ─── Life Events ─────────────────────────────────────────────────────────────
create table life_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references users(id) on delete cascade,
  event_type text not null,        -- new_mortgage|job_change|new_baby|large_deposit|retirement
  source text default 'plaid',     -- plaid|user_reported|document_upload
  raw_data jsonb,
  processed boolean default false,
  score_recalculated boolean default false,
  created_at timestamptz default now()
);

-- ─── Documents ───────────────────────────────────────────────────────────────
create table documents (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references users(id) on delete cascade,
  doc_type text,                   -- policy|pay_stub|401k_statement|will
  storage_path text,               -- Supabase Storage path
  ocr_status text default 'pending', -- pending|processing|done|failed
  extracted_data jsonb,
  created_at timestamptz default now()
);

-- ─── Product Embeddings (RAG) ─────────────────────────────────────────────────
create table product_embeddings (
  id uuid primary key default gen_random_uuid(),
  carrier text not null,
  product_name text not null,
  product_type text not null,
  description text,
  commission_min_usd integer,
  commission_max_usd integer,
  eligibility_states text[],
  embedding vector(1536),
  metadata jsonb,
  updated_at timestamptz default now()
);

create index idx_product_embeddings_vector on product_embeddings
  using ivfflat (embedding vector_cosine_ops);

-- ─── RLS Policies ────────────────────────────────────────────────────────────
alter table users enable row level security;
alter table protection_scores enable row level security;
alter table recommendations enable row level security;
alter table life_events enable row level security;
alter table documents enable row level security;

-- Users can only read/write their own data
create policy "users_own_data" on users for all using (auth.uid() = id);
create policy "scores_own_data" on protection_scores for all using (auth.uid() = user_id);
create policy "recs_own_data" on recommendations for all using (auth.uid() = user_id);
create policy "events_own_data" on life_events for all using (auth.uid() = user_id);
create policy "docs_own_data" on documents for all using (auth.uid() = user_id);

-- Audit log: insert from service role only, never deletable
alter table audit_log enable row level security;
create policy "audit_service_insert" on audit_log for insert to service_role with check (true);
create policy "audit_user_read" on audit_log for select using (auth.uid() = user_id);

-- ─── Seed: Product Embeddings (populated by seed script) ─────────────────────
-- Run: python api/db/seed_products.py after deploying schema
