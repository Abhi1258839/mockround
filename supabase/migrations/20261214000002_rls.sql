-- Row Level Security (CLAUDE.md sections 6 and 14).
--
-- Rule of thumb: a signed-in user can READ their own rows and DELETE their own data,
-- but anything that carries a score (sessions, rounds, submissions, scorecards, topic_scores)
-- is WRITTEN only by the API, which connects with a privileged role. Otherwise a student
-- could give themselves 100 with the public anon key.

alter table public.profiles          enable row level security;
alter table public.resumes           enable row level security;
alter table public.problems          enable row level security;
alter table public.problem_variants  enable row level security;
alter table public.interview_sessions enable row level security;
alter table public.rounds            enable row level security;
alter table public.turns             enable row level security;
alter table public.code_submissions  enable row level security;
alter table public.scorecards        enable row level security;
alter table public.topic_scores      enable row level security;
alter table public.experiences       enable row level security;
alter table public.usage             enable row level security;

-- Start from nothing for the browser roles, then grant exactly what's needed.
revoke all on all tables in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;

-- profiles
grant select, update (name, college, branch, grad_year) on public.profiles to authenticated;
create policy "own profile: read"   on public.profiles for select to authenticated using (id = auth.uid());
create policy "own profile: update" on public.profiles for update to authenticated using (id = auth.uid()) with check (id = auth.uid());

-- resumes
grant select, delete on public.resumes to authenticated;
create policy "own resumes: read"   on public.resumes for select to authenticated using (user_id = auth.uid());
create policy "own resumes: delete" on public.resumes for delete to authenticated using (user_id = auth.uid());

-- interview_sessions
grant select, delete on public.interview_sessions to authenticated;
create policy "own sessions: read"   on public.interview_sessions for select to authenticated using (user_id = auth.uid());
create policy "own sessions: delete" on public.interview_sessions for delete to authenticated using (user_id = auth.uid());

-- Child tables: visible when the parent session is yours.
create or replace function public.owns_session(sid uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.interview_sessions s where s.id = sid and s.user_id = auth.uid());
$$;
create or replace function public.owns_round(rid uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.rounds r join public.interview_sessions s on s.id = r.session_id
    where r.id = rid and s.user_id = auth.uid());
$$;

grant select on public.rounds, public.turns, public.code_submissions, public.scorecards to authenticated;
create policy "own rounds: read"      on public.rounds           for select to authenticated using (public.owns_session(session_id));
create policy "own turns: read"       on public.turns            for select to authenticated using (public.owns_round(round_id));
create policy "own submissions: read" on public.code_submissions for select to authenticated using (public.owns_round(round_id));
create policy "own scorecards: read"  on public.scorecards       for select to authenticated using (public.owns_session(session_id));

-- topic_scores
grant select on public.topic_scores to authenticated;
create policy "own topic scores: read" on public.topic_scores for select to authenticated using (user_id = auth.uid());

-- Problem bank: everyone signed in reads verified variants, but never the server-only columns.
-- RLS filters rows; column grants hide columns (reference_solution, tricky_inputs, followups, hints).
grant select on public.problems to authenticated;
create policy "problems: read" on public.problems for select to authenticated using (true);

grant select (id, problem_id, twist_type, title, statement, examples, constraints, difficulty,
              starter_code, optimal_time, optimal_space, verified, verified_at)
  on public.problem_variants to authenticated;
create policy "verified variants: read" on public.problem_variants for select to authenticated using (verified);

-- Experiences: read approved ones (and your own pending ones); add your own, never pre-approved.
grant select on public.experiences to authenticated;
grant insert (company, role, month, on_campus, rounds_summary, topics, notes, user_id) on public.experiences to authenticated;
create policy "experiences: read approved or own" on public.experiences for select to authenticated
  using (approved or user_id = auth.uid());
create policy "experiences: add own" on public.experiences for insert to authenticated
  with check (user_id = auth.uid() and approved = false);

-- usage: no grants; server only.

-- Batch-wide numbers for the Home screen. Security definer so it can count across users,
-- but it only returns aggregates, never anyone's rows.
create or replace function public.batch_stats(p_role text)
returns table (interviews_this_week bigint, most_missed_subject text, most_missed_topic text)
language sql stable security definer set search_path = '' as $$
  select
    (select count(*) from public.interview_sessions s
      where s.role = p_role and s.started_at > now() - interval '7 days'),
    t.subject, t.topic
  from (select null) as one
  left join lateral (
    select ts.subject, ts.topic from public.topic_scores ts
    group by ts.subject, ts.topic
    having count(*) >= 1
    order by avg(ts.avg_score) asc, count(*) desc
    limit 1
  ) t on true;
$$;
revoke all on function public.batch_stats(text) from public, anon;
grant execute on function public.batch_stats(text) to authenticated, service_role;

-- Resume PDFs live in a private Storage bucket, one folder per user.
-- (Skipped automatically when the storage schema isn't there, e.g. plain Postgres in tests.)
do $$
begin
  if exists (select 1 from information_schema.schemata where schema_name = 'storage') then
    insert into storage.buckets (id, name, public) values ('resumes', 'resumes', false)
      on conflict (id) do nothing;
    execute 'drop policy if exists "own resume files: read" on storage.objects';
    execute 'drop policy if exists "own resume files: delete" on storage.objects';
    execute $p$create policy "own resume files: read" on storage.objects for select to authenticated
      using (bucket_id = 'resumes' and (storage.foldername(name))[1] = auth.uid()::text)$p$;
    execute $p$create policy "own resume files: delete" on storage.objects for delete to authenticated
      using (bucket_id = 'resumes' and (storage.foldername(name))[1] = auth.uid()::text)$p$;
  end if;
end $$;

-- Percent of this month's scorecards for a role that scored at least p_score ("Top 22%").
create or replace function public.batch_rank(p_role text, p_score numeric) returns numeric
language sql stable security definer set search_path = '' as $$
  select case when count(*) = 0 then null
    else 100.0 * count(*) filter (where c.overall >= p_score) / count(*) end
  from public.scorecards c join public.interview_sessions s on s.id = c.session_id
  where s.role = p_role and c.created_at > now() - interval '30 days';
$$;
revoke all on function public.batch_rank(text, numeric) from public, anon;
grant execute on function public.batch_rank(text, numeric) to authenticated, service_role;

-- The trigger function is not something the browser should call directly.
revoke all on function public.handle_new_user() from public, anon, authenticated;

-- The API reads a user's own data as the `authenticated` role (so RLS applies to it too),
-- which needs the connecting role to be a member of `authenticated`. Supabase usually sets
-- this up already; this makes sure, and does nothing if it can't.
do $$
begin
  if not pg_has_role(current_user, 'authenticated', 'member') then
    execute format('grant authenticated to %I', current_user);
  end if;
exception when others then
  raise notice 'Could not grant authenticated to %: %', current_user, sqlerrm;
end $$;
