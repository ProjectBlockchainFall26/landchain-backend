-- LandChain: database setup for the Supabase project (task A1, spec 5.6).
-- Django owns every table inside the `landchain` schema through its own migrations (python manage.py migrate);
-- this file only prepares the extensions and the empty schema.

-- PostGIS lives in `public` on purpose: Django connects with search_path=landchain,public (config/settings.py),
-- so the geometry type and ST_* functions must resolve from `public`.
create extension if not exists postgis with schema public;
create extension if not exists pgcrypto with schema extensions;

create schema if not exists landchain;

-- Never expose Django's tables through PostgREST: `landchain` stays out of API -> Exposed schemas, and the
-- browser roles get no rights on it at all (defence in depth if someone adds it to the exposed list later).
revoke all on schema landchain from anon, authenticated;
alter default privileges in schema landchain revoke all on tables from anon, authenticated;
alter default privileges in schema landchain revoke all on sequences from anon, authenticated;
alter default privileges in schema landchain revoke all on functions from anon, authenticated;

-- Django connects as `postgres` and creates its tables here.
grant usage, create on schema landchain to postgres;
