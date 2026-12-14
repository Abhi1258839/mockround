-- MockRound schema (CLAUDE.md section 6).
-- Small additions beyond section 6 are marked "added in Phase 2" and explained in docs/DECISIONS.md.

create extension if not exists pgcrypto;

create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  name text, college text, branch text, grad_year int,
  created_at timestamptz default now()
);

create table public.resumes (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  storage_path text not null,
  file_name text,                    -- added in Phase 2: shown in Setup
  parsed jsonb,                      -- {projects:[{name, stack, claims[]}], skills[], experience[]}
  created_at timestamptz default now()
);
create index resumes_user_idx on public.resumes (user_id, created_at desc);

create table public.problems (
  id uuid primary key default gen_random_uuid(),
  slug text unique, title text, pattern text,
  difficulty text check (difficulty in ('easy','medium','hard'))
);

create table public.problem_variants (
  id uuid primary key default gen_random_uuid(),
  problem_id uuid references public.problems(id) on delete cascade,
  twist_type text check (twist_type in ('constraint','output','condition','structure','input','combine')),
  title text, statement text not null, examples jsonb, constraints text,
  difficulty text check (difficulty in ('easy','medium','hard')),
  starter_code jsonb not null default '{}'::jsonb,   -- added in Phase 2: {cpp, java, python, javascript}
  reference_solution text not null,
  optimal_time text, optimal_space text,
  tricky_inputs jsonb not null,
  followups jsonb not null,
  hints jsonb not null,
  verified boolean default false,
  verified_at timestamptz
);
create index problem_variants_verified_idx on public.problem_variants (verified, difficulty);

create table public.interview_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  role text not null, difficulty text check (difficulty in ('standard','top')),
  mode text check (mode in ('voice','text')),
  language text, resume_id uuid references public.resumes(id) on delete set null,
  rounds_selected text[] not null default array['coding','fundamentals','resume'],  -- added in Phase 2
  current_round text,                -- added in Phase 2 (moves to Redis in Phase 4); null when finished
  status text default 'active' check (status in ('active','completed','abandoned')),
  practice_mode boolean default false,
  started_at timestamptz default now(), ended_at timestamptz
);
create index interview_sessions_user_idx on public.interview_sessions (user_id, started_at desc);

create table public.rounds (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.interview_sessions(id) on delete cascade,
  kind text check (kind in ('coding','fundamentals','resume')),
  score numeric, passed boolean, details jsonb not null default '{}'::jsonb,
  started_at timestamptz, ended_at timestamptz,
  unique (session_id, kind)
);

create table public.turns (
  id bigserial primary key,
  round_id uuid not null references public.rounds(id) on delete cascade,
  speaker text check (speaker in ('ai','user')),
  text text not null, topic text, depth int,
  t_offset_ms int,
  created_at timestamptz default now()
);

create table public.code_submissions (
  id uuid primary key default gen_random_uuid(),
  round_id uuid not null references public.rounds(id) on delete cascade,
  variant_id uuid references public.problem_variants(id),
  problem_index int not null default 0,   -- added in Phase 2: 0 or 1 within the round
  language text, code text not null,
  hints_used int default 0,
  review jsonb,
  explanation numeric,                    -- added in Phase 2: explanation + follow-up part (max 25)
  score numeric, fully_correct boolean,
  created_at timestamptz default now()
);
create index code_submissions_round_idx on public.code_submissions (round_id, problem_index);

create table public.scorecards (
  session_id uuid primary key references public.interview_sessions(id) on delete cascade,
  overall numeric, per_round jsonb, strengths jsonb, fixes jsonb,
  moments jsonb, filler_words jsonb, verdict text,
  created_at timestamptz default now()
);

create table public.topic_scores (
  user_id uuid references public.profiles(id) on delete cascade, subject text, topic text,
  attempts int default 0, avg_score numeric,
  primary key (user_id, subject, topic)
);

create table public.experiences (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references public.profiles(id) on delete set null,
  company text not null, role text not null, month date, on_campus boolean,
  rounds_summary text, topics text[], notes text,
  approved boolean default false,
  created_at timestamptz default now()
);

create table public.usage (
  session_id uuid references public.interview_sessions(id) on delete cascade,
  llm_tokens_in int, llm_tokens_out int, stt_seconds numeric, tts_chars int, cost_usd numeric
);

-- Create a profile row when someone signs up (Google gives us their name).
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (id, name)
  values (new.id, coalesce(new.raw_user_meta_data->>'full_name', new.raw_user_meta_data->>'name', split_part(new.email, '@', 1)))
  on conflict (id) do nothing;
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();
