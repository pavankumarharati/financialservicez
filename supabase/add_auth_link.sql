-- Link quiz users to Supabase Auth accounts so people can sign in and see
-- their score history. A quiz taker gets a users row right away (by email);
-- when they create an account with the same, confirmed email, the row is
-- linked through auth_user_id.

alter table users add column if not exists auth_user_id uuid unique
  references auth.users(id) on delete set null;

create index if not exists idx_users_auth_user on users(auth_user_id);

-- Row-level security: the earlier policies compared auth.uid() with
-- users.id, which never matched (users.id is not the auth id). Use the link.
drop policy if exists "users_own_data" on users;
drop policy if exists "scores_own_data" on protection_scores;
drop policy if exists "recs_own_data" on recommendations;
drop policy if exists "events_own_data" on life_events;
drop policy if exists "docs_own_data" on documents;
drop policy if exists "audit_user_read" on audit_log;

create policy "users_own_data" on users
  for select using (auth.uid() = auth_user_id);

create policy "scores_own_data" on protection_scores
  for select using (user_id in (select id from users where auth_user_id = auth.uid()));

create policy "recs_own_data" on recommendations
  for select using (user_id in (select id from users where auth_user_id = auth.uid()));

create policy "events_own_data" on life_events
  for select using (user_id in (select id from users where auth_user_id = auth.uid()));

create policy "docs_own_data" on documents
  for select using (user_id in (select id from users where auth_user_id = auth.uid()));

create policy "audit_user_read" on audit_log
  for select using (user_id in (select id from users where auth_user_id = auth.uid()));

drop policy if exists "apps_own_data" on applications;
create policy "apps_own_data" on applications
  for select using (user_id in (select id from users where auth_user_id = auth.uid()));
