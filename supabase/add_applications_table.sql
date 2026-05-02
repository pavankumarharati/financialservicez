-- Run after schema.sql

create table applications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references users(id) on delete cascade,
  score_id uuid references protection_scores(id),
  recommendation_id uuid references recommendations(id),

  -- Product
  product_type text not null,        -- term_life|iul|final_expense|will_trust|401k_rollover
  carrier text not null,
  coverage_amount_usd integer,
  term_years integer,
  monthly_premium_usd integer,

  -- Carrier application tracking
  carrier_application_id text,       -- ID returned by carrier API
  carrier_quote_id text,

  -- Status lifecycle
  status text default 'pending' not null,
  -- pending → submitted → under_review → approved → signature_requested → issued | declined | error

  -- Health questions snapshot (required by carrier APIs)
  health_answers jsonb default '{}',

  -- DocuSign
  docusign_envelope_id text,
  docusign_signing_url text,
  signed_at timestamptz,

  -- Timestamps
  applied_at timestamptz,
  approved_at timestamptz,
  issued_at timestamptz,
  declined_at timestamptz,
  error_message text,

  -- Commission tracking
  commission_usd integer,            -- in cents
  commission_paid_at timestamptz,

  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create index idx_applications_user on applications(user_id);
create index idx_applications_status on applications(status);

alter table applications enable row level security;
create policy "apps_own_data" on applications for all using (auth.uid() = user_id);

-- Trigger to keep updated_at current
create or replace function update_updated_at()
returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end;
$$;

create trigger applications_updated_at
  before update on applications
  for each row execute function update_updated_at();
