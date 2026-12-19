-- Set passwords for Supabase's built-in service roles so GoTrue (auth),
-- PostgREST (rest) and Realtime can log in. Mirrors the official
-- supabase/docker volumes/db/roles.sql. Runs once on first DB init.
\set pgpass `echo "$POSTGRES_PASSWORD"`

ALTER USER authenticator WITH PASSWORD :'pgpass';
ALTER USER pgbouncer WITH PASSWORD :'pgpass';
ALTER USER supabase_auth_admin WITH PASSWORD :'pgpass';
ALTER USER supabase_storage_admin WITH PASSWORD :'pgpass';
