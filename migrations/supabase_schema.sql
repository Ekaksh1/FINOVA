-- FINOVA Supabase Schema & Multi-Tenant Migration
-- Run this in the Supabase SQL Editor or via psql

-- Enable UUID extension
create extension if not exists "uuid-ossp";

-- Customers
create table if not exists public.customers (
    customer_id text primary key,
    tenant_id text default 'default_tenant',
    name text not null,
    email text,
    phone text,
    location text,
    kyc_status text default 'verified',
    account_creation_date timestamptz not null,
    risk_profile text default 'low',
    metadata jsonb default '{}'::jsonb,
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);
create index if not exists idx_customers_tenant on public.customers(tenant_id);

-- Merchants
create table if not exists public.merchants (
    merchant_id text primary key,
    tenant_id text default 'default_tenant',
    name text not null,
    category text not null,
    location text,
    mcc_code text,
    settlement_account text,
    metadata jsonb default '{}'::jsonb,
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);
create index if not exists idx_merchants_tenant on public.merchants(tenant_id);

-- Transactions
create table if not exists public.transactions (
    transaction_id text primary key,
    tenant_id text default 'default_tenant',
    customer_id text not null references public.customers(customer_id),
    merchant_id text not null references public.merchants(merchant_id),
    amount numeric not null,
    currency text default 'INR',
    timestamp timestamptz not null,
    payment_method text not null,
    status text not null,
    invoice_id text,
    settlement_id text,
    refund_status text,
    fees numeric default 0,
    location text,
    device_info text,
    metadata jsonb default '{}'::jsonb,
    created_at timestamptz default now()
);

create index if not exists idx_transactions_tenant on public.transactions(tenant_id);
create index if not exists idx_transactions_customer on public.transactions(customer_id);
create index if not exists idx_transactions_merchant on public.transactions(merchant_id);
create index if not exists idx_transactions_timestamp on public.transactions(timestamp);

-- Invoices
create table if not exists public.invoices (
    invoice_id text primary key,
    tenant_id text default 'default_tenant',
    transaction_id text not null references public.transactions(transaction_id),
    amount numeric not null,
    currency text default 'INR',
    issue_date timestamptz not null,
    due_date timestamptz not null,
    status text not null,
    metadata jsonb default '{}'::jsonb,
    created_at timestamptz default now()
);
create index if not exists idx_invoices_tenant on public.invoices(tenant_id);

-- Payments
create table if not exists public.payments (
    payment_id text primary key,
    tenant_id text default 'default_tenant',
    transaction_id text not null references public.transactions(transaction_id),
    amount numeric not null,
    currency text default 'INR',
    payment_date timestamptz not null,
    payment_method text not null,
    status text not null,
    metadata jsonb default '{}'::jsonb,
    created_at timestamptz default now()
);
create index if not exists idx_payments_tenant on public.payments(tenant_id);

-- Refunds
create table if not exists public.refunds (
    refund_id text primary key,
    tenant_id text default 'default_tenant',
    transaction_id text not null references public.transactions(transaction_id),
    amount numeric not null,
    currency text default 'INR',
    refund_date timestamptz not null,
    reason text,
    status text not null,
    metadata jsonb default '{}'::jsonb,
    created_at timestamptz default now()
);
create index if not exists idx_refunds_tenant on public.refunds(tenant_id);

-- Settlements
create table if not exists public.settlements (
    settlement_id text primary key,
    tenant_id text default 'default_tenant',
    merchant_id text not null references public.merchants(merchant_id),
    amount numeric not null,
    currency text default 'INR',
    settlement_date timestamptz not null,
    status text not null,
    transaction_ids text[] default array[]::text[],
    fees numeric default 0,
    metadata jsonb default '{}'::jsonb,
    created_at timestamptz default now()
);
create index if not exists idx_settlements_tenant on public.settlements(tenant_id);

-- Accounts
create table if not exists public.accounts (
    account_id text primary key,
    tenant_id text default 'default_tenant',
    customer_id text not null references public.customers(customer_id),
    account_type text not null,
    balance numeric not null,
    currency text default 'INR',
    created_at timestamptz default now(),
    status text not null,
    metadata jsonb default '{}'::jsonb
);
create index if not exists idx_accounts_tenant on public.accounts(tenant_id);

-- Payment Methods
create table if not exists public.payment_methods (
    method_id text primary key,
    tenant_id text default 'default_tenant',
    customer_id text not null references public.customers(customer_id),
    method_type text not null,
    last_four text,
    is_active boolean default true,
    created_at timestamptz default now(),
    metadata jsonb default '{}'::jsonb
);
create index if not exists idx_payment_methods_tenant on public.payment_methods(tenant_id);

-- Anomaly Detection Results
create table if not exists public.anomaly_results (
    transaction_id text primary key references public.transactions(transaction_id),
    tenant_id text default 'default_tenant',
    is_anomaly boolean not null,
    anomaly_score double precision not null,
    anomaly_types text[] default array[]::text[],
    detection_method text not null,
    confidence double precision not null,
    features jsonb default '{}'::jsonb,
    explanation text default '',
    detected_at timestamptz default now()
);
create index if not exists idx_anomaly_results_tenant on public.anomaly_results(tenant_id);

-- Risk Assessments
create table if not exists public.risk_assessments (
    transaction_id text primary key references public.transactions(transaction_id),
    tenant_id text default 'default_tenant',
    risk_score double precision not null,
    risk_level text not null,
    risk_factors jsonb default '[]'::jsonb,
    estimated_exposure numeric not null,
    recommended_action text not null,
    explanation text not null,
    assessed_at timestamptz default now()
);
create index if not exists idx_risk_assessments_tenant on public.risk_assessments(tenant_id);

-- Reconciliation Matches
create table if not exists public.reconciliation_matches (
    match_id text primary key,
    tenant_id text default 'default_tenant',
    transaction_id text references public.transactions(transaction_id),
    payment_id text references public.payments(payment_id),
    invoice_id text references public.invoices(invoice_id),
    settlement_id text references public.settlements(settlement_id),
    status text not null,
    amount_difference numeric default 0,
    timing_difference_seconds integer,
    notes text default '',
    metadata jsonb default '{}'::jsonb,
    created_at timestamptz default now()
);
create index if not exists idx_recon_matches_tenant on public.reconciliation_matches(tenant_id);
create index if not exists idx_recon_matches_txn on public.reconciliation_matches(transaction_id);

-- Audit Entries
create table if not exists public.audit_entries (
    audit_id text primary key,
    tenant_id text default 'default_tenant',
    transaction_id text,
    action text not null,
    event text not null,
    data_used jsonb default '{}'::jsonb,
    model_version text,
    features_used text[] default array[]::text[],
    analysis text default '',
    risk_score double precision,
    recommendation text default '',
    human_decision text,
    action_taken text,
    outcome text,
    created_at timestamptz default now(),
    created_by text default 'system'
);
create index if not exists idx_audit_entries_tenant on public.audit_entries(tenant_id);
create index if not exists idx_audit_entries_txn on public.audit_entries(transaction_id);
create index if not exists idx_audit_entries_action on public.audit_entries(action);
create index if not exists idx_audit_entries_created on public.audit_entries(created_at);

-- Controller Tool Calls
create table if not exists public.controller_tool_calls (
    tool_call_id text primary key,
    tenant_id text default 'default_tenant',
    tool_name text not null,
    arguments jsonb default '{}'::jsonb,
    result jsonb default '{}'::jsonb,
    success boolean not null,
    error text,
    execution_time_ms double precision,
    called_at timestamptz default now()
);
create index if not exists idx_tool_calls_tenant on public.controller_tool_calls(tenant_id);
create index if not exists idx_tool_calls_name on public.controller_tool_calls(tool_name);

-- Ensure tenant_id column exists on all tables (idempotent — handles pre-existing tables without it)
alter table public.customers add column if not exists tenant_id text default 'default_tenant';
alter table public.merchants add column if not exists tenant_id text default 'default_tenant';
alter table public.transactions add column if not exists tenant_id text default 'default_tenant';
alter table public.invoices add column if not exists tenant_id text default 'default_tenant';
alter table public.payments add column if not exists tenant_id text default 'default_tenant';
alter table public.refunds add column if not exists tenant_id text default 'default_tenant';
alter table public.settlements add column if not exists tenant_id text default 'default_tenant';
alter table public.accounts add column if not exists tenant_id text default 'default_tenant';
alter table public.payment_methods add column if not exists tenant_id text default 'default_tenant';
alter table public.anomaly_results add column if not exists tenant_id text default 'default_tenant';
alter table public.risk_assessments add column if not exists tenant_id text default 'default_tenant';
alter table public.reconciliation_matches add column if not exists tenant_id text default 'default_tenant';
alter table public.audit_entries add column if not exists tenant_id text default 'default_tenant';
alter table public.controller_tool_calls add column if not exists tenant_id text default 'default_tenant';

-- Reload PostgREST schema cache so it picks up the new columns
notify pgrst, 'reload schema';

-- Multi-Tenant Row Level Security (RLS) Policies
alter table public.customers enable row level security;
drop policy if exists tenant_isolation_customers on public.customers;
create policy tenant_isolation_customers on public.customers
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.merchants enable row level security;
drop policy if exists tenant_isolation_merchants on public.merchants;
create policy tenant_isolation_merchants on public.merchants
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.transactions enable row level security;
drop policy if exists tenant_isolation_transactions on public.transactions;
create policy tenant_isolation_transactions on public.transactions
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.invoices enable row level security;
drop policy if exists tenant_isolation_invoices on public.invoices;
create policy tenant_isolation_invoices on public.invoices
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.payments enable row level security;
drop policy if exists tenant_isolation_payments on public.payments;
create policy tenant_isolation_payments on public.payments
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.refunds enable row level security;
drop policy if exists tenant_isolation_refunds on public.refunds;
create policy tenant_isolation_refunds on public.refunds
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.settlements enable row level security;
drop policy if exists tenant_isolation_settlements on public.settlements;
create policy tenant_isolation_settlements on public.settlements
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.accounts enable row level security;
drop policy if exists tenant_isolation_accounts on public.accounts;
create policy tenant_isolation_accounts on public.accounts
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.payment_methods enable row level security;
drop policy if exists tenant_isolation_payment_methods on public.payment_methods;
create policy tenant_isolation_payment_methods on public.payment_methods
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.anomaly_results enable row level security;
drop policy if exists tenant_isolation_anomaly_results on public.anomaly_results;
create policy tenant_isolation_anomaly_results on public.anomaly_results
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.risk_assessments enable row level security;
drop policy if exists tenant_isolation_risk_assessments on public.risk_assessments;
create policy tenant_isolation_risk_assessments on public.risk_assessments
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.reconciliation_matches enable row level security;
drop policy if exists tenant_isolation_reconciliation_matches on public.reconciliation_matches;
create policy tenant_isolation_reconciliation_matches on public.reconciliation_matches
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.audit_entries enable row level security;
drop policy if exists tenant_isolation_audit_entries on public.audit_entries;
create policy tenant_isolation_audit_entries on public.audit_entries
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));

alter table public.controller_tool_calls enable row level security;
drop policy if exists tenant_isolation_controller_tool_calls on public.controller_tool_calls;
create policy tenant_isolation_controller_tool_calls on public.controller_tool_calls
  for all using (tenant_id = coalesce(auth.jwt() ->> 'tenant_id', 'default_tenant'));
