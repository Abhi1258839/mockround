-- One fake past interview, so Home, Progress and the scorecard have something to show.
-- It's a function because a real user id only exists after you sign in. Run once in the SQL editor:
--   select public.seed_demo_history(id) from auth.users where email = 'you@gmail.com';
create or replace function public.seed_demo_history(uid uuid) returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  sid uuid;
  rid uuid;
  v1 uuid;
  v2 uuid;
begin
  insert into public.profiles (id) values (uid) on conflict (id) do nothing;
  select id into v1 from public.problem_variants where title = 'Pair with gap';
  select id into v2 from public.problem_variants where title = 'Total covered length';

  insert into public.interview_sessions (user_id, role, difficulty, mode, language, status, current_round, started_at, ended_at)
  values (uid, 'sde-intern', 'standard', 'text', 'cpp', 'completed', null, now() - interval '2 days', now() - interval '2 days' + interval '68 minutes')
  returning id into sid;

  insert into public.rounds (session_id, kind, score, passed, details, started_at, ended_at)
  values (sid, 'coding', 66, true,
    jsonb_build_object('problems', jsonb_build_array(
      jsonb_build_object('variant_id', v1, 'hints_used', 0),
      jsonb_build_object('variant_id', v2, 'hints_used', 1)), 'current', 1, 'stage', 'result', 'demo', true),
    now() - interval '2 days', now() - interval '2 days' + interval '44 minutes')
  returning id into rid;
  insert into public.code_submissions (round_id, variant_id, problem_index, language, code, hints_used, review, explanation, score, fully_correct)
  values
    (rid, v1, 0, 'cpp', '// demo submission', 0, '{"demo": true}'::jsonb, 18, 78, true),
    (rid, v2, 1, 'cpp', '// demo submission', 1, '{"demo": true}'::jsonb, 12, 54, false);

  insert into public.rounds (session_id, kind, score, passed, details, started_at, ended_at)
  values (sid, 'fundamentals', 58, null, '{"demo": true}'::jsonb, now() - interval '2 days' + interval '44 minutes', now() - interval '2 days' + interval '59 minutes'),
         (sid, 'resume', 70, null, '{"demo": true}'::jsonb, now() - interval '2 days' + interval '59 minutes', now() - interval '2 days' + interval '68 minutes');

  insert into public.scorecards (session_id, overall, per_round, strengths, fixes, moments, filler_words, verdict)
  values (sid, 64,
    '{"coding": {"score": 66, "passed": true}, "fundamentals": {"score": 58}, "resume": {"score": 70}}'::jsonb,
    '["Problem 1 was fully correct without hints", "Clear answers about your own project"]'::jsonb,
    '[{"text": "DBMS: Indexing", "href": "/practice"}, {"text": "Edge cases on interval problems", "href": "/practice"}]'::jsonb,
    '[]'::jsonb, '{}'::jsonb,
    'Likely to clear a standard SDE intern loop');

  insert into public.topic_scores (user_id, subject, topic, attempts, avg_score) values
    (uid, 'DBMS', 'Indexing', 1, 42), (uid, 'OS', 'Processes and threads', 1, 55),
    (uid, 'DSA', 'Hashing', 1, 75), (uid, 'OOP', 'Polymorphism', 1, 70), (uid, 'CN', 'TCP vs UDP', 1, 48)
  on conflict (user_id, subject, topic) do nothing;
  return sid;
end;
$$;
revoke all on function public.seed_demo_history(uuid) from public, anon, authenticated;
