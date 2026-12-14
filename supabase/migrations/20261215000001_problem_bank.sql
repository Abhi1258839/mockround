-- Phase 3: columns the problem bank pipeline (bank/) fills in. Safe to run more than once.
alter table public.problem_variants add column if not exists variant_key text;      -- "<base-slug>--<twist-slug>", stable id across re-loads
alter table public.problem_variants add column if not exists brute_force text;      -- server-only: slow but obviously correct solution (Python)
alter table public.problem_variants add column if not exists signature jsonb;       -- {name, params:[{name,type}], returns}
alter table public.problem_variants add column if not exists compare text default 'exact';  -- exact | unordered | float
alter table public.problem_variants add column if not exists verification jsonb;    -- sandbox summary: random cases, timings, harness version
alter table public.problem_variants add column if not exists source text default 'seed';    -- llm | session | seed
create unique index if not exists problem_variants_variant_key_idx on public.problem_variants (variant_key);

-- The browser's column grants (see the RLS migration) don't list these columns, so they stay server-only.
-- Signature is harmless but the browser never needs it: starter_code already carries it per language.
