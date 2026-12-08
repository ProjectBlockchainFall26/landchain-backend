-- PostGIS must live in `public` (Django's search_path is landchain,public), which puts its table
-- `spatial_ref_sys` and its SECURITY DEFINER functions in the schema PostgREST exposes. LandChain never uses
-- PostgREST (the browser only talks to Django and Supabase Auth), so the browser roles get no access to them.
-- NOTE: on hosted Supabase these revokes are no-ops: supabase_admin owns the PostGIS objects and made the grants,
-- so `postgres` can't take them back. The security advisor findings ("RLS Disabled in Public" on
-- spatial_ref_sys, SECURITY DEFINER st_estimatedextent) are closed by removing `public` from
-- Dashboard -> API -> Exposed schemas (LandChain never uses PostgREST). See supabase/README.md.
-- Kept because it is recorded as applied on the project; it does work on a self-managed Postgres.
revoke all on table public.spatial_ref_sys from anon, authenticated;

revoke execute on function public.st_estimatedextent(text, text) from public, anon, authenticated;
revoke execute on function public.st_estimatedextent(text, text, text) from public, anon, authenticated;
revoke execute on function public.st_estimatedextent(text, text, text, boolean) from public, anon, authenticated;
