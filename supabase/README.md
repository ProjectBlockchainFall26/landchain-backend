# Supabase migrations

Infrastructure for the LandChain Supabase project (spec 5.6): extensions, the `landchain` schema and the
private `parcel-documents` bucket. Django's own tables are **not** here: they come from
`python manage.py migrate`, which creates them inside the `landchain` schema.

**Project:** `landchain`, ref `concjsrwtklfdwzpjhlw`, region eu-west-2 (London),
URL `https://concjsrwtklfdwzpjhlw.supabase.co`. File names match the versions recorded on the project
(`supabase migration list` shows them as applied).

| File | What it does |
|---|---|
| `migrations/20261208124936_landchain_schema.sql` | PostGIS (in `public`, because Django's search path is `landchain,public`), pgcrypto, the `landchain` schema, no rights for `anon` / `authenticated` |
| `migrations/20261208124942_parcel_documents_bucket.sql` | Private bucket `parcel-documents`, 20 MB, PDF / JPEG / PNG, no policies |
| `migrations/20261208125014_lock_postgis_public_objects.sql` | Revokes browser access to PostGIS objects in `public` (no-op on hosted Supabase; see below) |

## Apply

```bash
supabase link --project-ref concjsrwtklfdwzpjhlw   # once
supabase db push                                   # applies anything not yet applied
python manage.py migrate                           # then Django's tables, with DATABASE_URL = the session pooler
```

Add new infrastructure changes as a new file `migrations/<UTC yyyymmddhhmmss>_<name>.sql`; never edit one that
has been applied.

## Dashboard settings (not expressible as SQL)

- **API → Exposed schemas: remove `public`** (and never add `landchain`). LandChain never uses PostgREST, and
  PostGIS in `public` otherwise lets the anon key edit `spatial_ref_sys` and call `st_estimatedextent`
  (security advisor: "RLS Disabled in Public"). Leave `graphql_public` or nothing.
- Auth → Providers: Email on (confirm email on in production), Phone if SMS is configured.
- Auth → URL configuration: Site URL = the frontend URL; redirect URLs include `http://localhost:5173/**`
  and `https://landchain-web-production.linostdarikai.workers.dev/**`.
- Backend `.env`: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET` (legacy HS256 projects only),
  `DATABASE_URL` (session pooler, port 5432). Frontend: `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`.
