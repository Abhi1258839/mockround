-- Phase 4: live AI twists of verified variants (CLAUDE.md 8.1). Safe to run more than once.
-- Server-only: holds the twist's reference solution and tests, so the browser roles get no access.
create table if not exists public.problem_twists (
  id uuid primary key default gen_random_uuid(),
  round_id uuid references public.rounds(id) on delete cascade,
  problem_index int not null,
  variant_id uuid references public.problem_variants(id),
  passed boolean not null,
  content jsonb,          -- writer output: statement, examples, reference solution, tests, hints, follow-ups
  check_result jsonb,     -- checker output + mismatches
  reason text,
  ms int,
  created_at timestamptz default now()
);
create index if not exists problem_twists_round_idx on public.problem_twists (round_id, problem_index);
alter table public.problem_twists enable row level security;
revoke all on public.problem_twists from anon, authenticated;
