-- Phase 5: Rounds 2 and 3 (CLAUDE.md 9, 10). Safe to run more than once.

-- Resume parsing status and the student's confirmation of the parsed result.
alter table public.resumes add column if not exists parse_status text default 'none';
alter table public.resumes add column if not exists parse_error text;
alter table public.resumes add column if not exists parse_started_at timestamptz;
alter table public.resumes add column if not exists confirmed boolean not null default false;
update public.resumes set parse_status = 'done' where parsed is not null and parse_status = 'none';

-- pgvector for the Round 3 comparison.
create schema if not exists extensions;
create extension if not exists vector with schema extensions;

-- One anonymised record per judged Round 3 claim. Server-only: no browser role can read it.
-- No names, contact details or raw resume text: project type, stack, claimed ownership, score, reason.
create table if not exists public.resume_claim_records (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.interview_sessions(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  claim_index int not null,
  role text not null,
  college text,                 -- student-entered, lower-cased; used only for "vs your college"
  project_type text,
  stack text[],
  ownership text,
  score numeric not null,       -- judge's 0-100
  reason text,
  embedding extensions.vector(768),
  created_at timestamptz default now(),
  unique (session_id, claim_index)
);
create index if not exists resume_claim_records_role_idx on public.resume_claim_records (role, college);
create index if not exists resume_claim_records_emb_idx
  on public.resume_claim_records using hnsw (embedding extensions.vector_cosine_ops);
alter table public.resume_claim_records enable row level security;
revoke all on public.resume_claim_records from anon, authenticated;

-- College tier and NIRF rank for the comparison groups and the college factor (15 Dec 2026).
alter table public.resume_claim_records add column if not exists college_tier text;
alter table public.resume_claim_records add column if not exists college_rank int;
create index if not exists resume_claim_records_tier_idx on public.resume_claim_records (role, college_tier);
