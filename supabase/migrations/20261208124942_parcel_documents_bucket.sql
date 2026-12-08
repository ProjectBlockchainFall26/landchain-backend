-- Private document vault (spec 5.6 step 6, section 9.4). Files are stored content-addressed at
-- parcel-documents/<sha256>. No storage policies for anon or authenticated: only Django, with the
-- service-role key, reads and writes the bucket, and hands out 60-second signed URLs.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('parcel-documents', 'parcel-documents', false, 20971520,
        array['application/pdf', 'image/jpeg', 'image/png'])
on conflict (id) do update
  set public = excluded.public,
      file_size_limit = excluded.file_size_limit,
      allowed_mime_types = excluded.allowed_mime_types;
