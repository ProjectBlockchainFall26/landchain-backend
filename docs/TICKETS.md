# LandChain: deployment and integration tickets

A running log of what was asked and what was done, across `landchain-backend`, `landchain-web` and
`landchain-contracts`. Newest tickets at the bottom. Ticket IDs E5 onwards are provisional: rename them to match
GitHub issues when those are opened.

Status: **Done** · **In progress** · **Blocked** (needs a person) · **Planned** (agreed, not started) · **Proposed** (needs a decision)

| ID | Ticket | Repo(s) | Status |
|---|---|---|---|
| E4 | Backend Docker deploy (droplet, Caddy, Cloudflare) | backend | In progress (owner's branch) |
| E5 | Frontend on Cloudflare Workers + `production` environment | web | Done |
| E6 | Supabase project + infrastructure migrations | backend, Supabase | Done, 2 manual steps left |
| E7 | Backend and frontend env templates point at the same services | backend, web | Done |
| J4 | Frontend talks to the chain only through the backend | web | Done, end-to-end test passes |
| E8 | Backend Docker image builds slowly / fails | backend | Done, image builds |
| E9 | CI/CD: deploy the frontend to Cloudflare from GitHub | web | Done, needs `CLOUDFLARE_API_TOKEN` |
| E10 | Minimise on-chain data: only parcel ID, boundary and owner on chain | contracts, backend, web | Done locally, not committed in backend |

---

## E4 · Backend Docker deploy
**Asked:** deploy the Django backend (droplet + Caddy + Cloudflare). This is the branch `feature/E4-docker-deploy`
with uncommitted work by its owner (`Dockerfile`, `docker-compose.prod.yml`, `Caddyfile`, `docs/deploy.md`,
`scripts/deploy.sh`, `.env.production.example`).
**Done here:** only what E6–E8 needed (env template values, the Dockerfile speed-up). The droplet deploy itself is the
owner's.
**Open:** API domain (`api.<domain>`) not chosen yet; droplet `139.59.183.58` doesn't answer `/api/v1/health`.

## E5 · Frontend on Cloudflare
**Asked:** deploy `landchain-web` to Cloudflare Pages with an environment.
**Done:**
- The app is TanStack Start with server rendering, so it builds to a **Cloudflare Worker**, not a static Pages site
  (no Pages project existed for LandChain; the account's two Pages projects belong to health-lens).
- `wrangler.jsonc` with a `production` environment → worker **`landchain-web-production`**,
  https://landchain-web-production.linostdarikai.workers.dev (verified: `/`, `/parcels`, `/login`, `/register`,
  `/title/…` answer 200, unknown paths 404).
- `.env.production` (public build values, committed), `npm run deploy:production`.
**Branch:** `landchain-web` `feature/E5-cloudflare-deploy` (not committed yet).

## E6 · Supabase project + migrations
**Asked:** set up the project in my Supabase (organisation "linostdarikai-gmailcom's projects") and keep a
migrations folder in the backend.
**Done:**
- Project **`landchain`**, ref `concjsrwtklfdwzpjhlw`, eu-west-2 (London), free plan.
- `supabase/migrations/` in the backend, file names equal to the versions recorded on the project:
  - `20261208124936_landchain_schema.sql`: PostGIS (in `public`, because Django's search path is `landchain,public`),
    pgcrypto, schema `landchain`, no rights for `anon` / `authenticated`.
  - `20261208124942_parcel_documents_bucket.sql`: private bucket `parcel-documents`, 20 MB, PDF/JPEG/PNG, no policies.
  - `20261208125014_lock_postgis_public_objects.sql`: revokes on PostGIS objects; a no-op on hosted Supabase (kept
    because it is recorded as applied).
- Verified with SQL: extensions, schema rights, bucket settings.
- `supabase/README.md`: how to apply, and the dashboard-only settings.
**Open (needs the project owner):**
1. Security advisor error "RLS Disabled in Public" on `spatial_ref_sys` (+ `st_estimatedextent` warnings): the anon key
   can edit that PostGIS table through the REST API. Fix: Dashboard → API → Exposed schemas → remove `public`
   (LandChain never uses PostgREST). Moving PostGIS to `extensions` was proposed and declined.
2. Backend `.env` on the droplet: database password, service-role key, session-pooler `DATABASE_URL`; then
   `python manage.py migrate`.
3. Auth → URL configuration: Site URL + redirect URLs for localhost and the Worker URL.

## E7 · Frontend and backend in step
**Asked:** make sure the frontend and backend point at the same services.
**Done:**
- Backend `.env.example` / `.env.production.example`: `SUPABASE_URL` = the new project, pooler URL template for
  eu-west-2, `CORS_ALLOWED_ORIGINS` + `SITE_DOMAIN`/`SITE_URI` = the Worker URL, CORS regex for Worker preview URLs.
- Frontend `.env.example` / `.env.production`: `VITE_API_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`.
  `VITE_CHAIN_ID` / `VITE_RPC_URL` removed: the chain now comes from the backend's `GET /config`.
**Open:** production `VITE_API_URL` stays empty until the API domain exists (the app then says so instead of failing
silently). Set it as the GitHub variable `VITE_API_URL` (E9).

## J4 · Frontend → backend for all contract work
**Asked:** the frontend must go through the backend for anything contract related.
**Done** (`landchain-web`, spec section 16 migration map):
- New `src/lib/landchain/api.ts` (fetch helper, error shape, spec section 8 types) and `auth.ts` (Supabase Auth, or the
  local backend's `X-Dev-User` dev login).
- `chain/snapshot.ts` builds the screens' `ChainState` from `/parcels`, `/parcels/{id}`, `/history`, `/payments`,
  `/applications`, `/transfers`, `/identities`, `/activity`, `/me/notifications`, `/me/enquiries`.
- `store.ts`: every write is a backend transaction intent (spec 6.3). Officer actions → officer endpoints with
  `?wait=true` (backend role wallets sign). Citizen actions → backend prepares, MetaMask signs exactly that
  transaction, or `dev-sign` on local Ganache. Wallet linking with Sign-In with Ethereum (`/auth/wallet/*`).
- `chain/client.ts`: no more RPC reads or officer signing in the browser; only MetaMask.
- Documents upload to `POST /documents` before the application; "Open" uses signed URLs; fingerprint check via
  `/documents/check`. Enquiries go to the backend. Receipt page gas costs from `/parcels/{id}/receipt`.
- Login page: Supabase email/password + demo accounts from `/dev/demo-accounts`.
- Transfer dialog: type the buyer's public ID; `/identities/lookup` says only whether they can receive a title.
- `src/test/chain.e2e.test.ts` rewritten to run through the backend (uses the merged "Lands Commission" officer, E3).
**Checked:** `tsc` clean, unit tests pass, production build OK. **End-to-end (2026-12-08):** backend in Docker
(E8 image) + local Postgres/PostGIS + Redis + freshly seeded Ganache; `src/test/chain.e2e.test.ts` passes 5/5 (seeded
register, refused call, citizen can't approve, full parcel life, registrar settles the seeded transfer).
Fix found on the way: the e2e test ran in jsdom, whose `FormData`/`File` Node's `fetch` can't send, so uploads hung.
It now runs in the Node environment (commit `0ac25bc`, pushed to PR #7). The browser app was never affected.
The generated ABI/deployment files and `npm run contracts:sync` are no longer used by the app; remove them in a
follow-up once the team agrees.

## E8 · Why the backend image took so long
**Asked:** why is the backend image taking so long?
**Found:** it had failed after 12 minutes. The build stage installed `libgdal-dev libgeos-dev libproj-dev`
(~150 MB with Boost, HDF5, etc.) at ~200 KB/s from the Debian mirror, which then returned 403s and timeouts.
Nothing compiles against those headers: `shapely`, `pyproj`, `psycopg[binary]` ship wheels; Django only needs the GDAL
runtime, which the final stage installs.
**Done:** the build stage installs no system packages at all (every dependency has an arm64/amd64 wheel), and the
runtime stage fetches `gdal-bin` from the Debian mirror over HTTPS (plain HTTP was being corrupted on this network:
403s and hash mismatches). The image now builds.

## E9 · CI/CD: frontend to Cloudflare
**Asked:** CI/CD that deploys the frontend to Cloudflare.
**Done:** `landchain-web/.github/workflows/deploy.yml`
- Pull request → typecheck, unit tests, production build, upload a **preview version** (own `*.workers.dev` URL,
  commented on the PR; production untouched).
- Push to `main` → same checks, then `wrangler deploy --env production`.
- `wrangler.jsonc`: `preview_urls` + `workers_dev` on. Dry-run of the exact deploy command passes.
**Done since:** GitHub environments `production` (deploys only from `main`) and `preview` created; secret
`CLOUDFLARE_ACCOUNT_ID` set.
**Open (repo admin):** create a Cloudflare API token ("Edit Cloudflare Workers" template) in the dashboard and run
`gh secret set CLOUDFLARE_API_TOKEN -R ProjectBlockchainFall26/landchain-web`. Tokens can't be created from here.
Optionally the variable `VITE_API_URL` once the API domain exists.

## E10 · Minimise on-chain data
**Asked:** take everything that can live in the database (names and other details) off the chain; on chain keep only
the essentials: the parcel ID and the part of the map (boundary coordinates) the owner holds.

**Before:** `TitleRegistry.submitApplication` put on chain the parcel ID, interest, allodial holder name, region,
location, plan number, GhanaPostGPS address, acres, boundary and document types + fingerprints; rejections carried a
free-text reason; `FeeLedger` held every fee amount and receipt hash.

**Decided** (proposal accepted as written): on chain only parcel ID, boundary, owner + owner history, status, token id
and one `recordHash`; document fingerprints go inside the hashed record; fees and rejection reasons off chain.

**Done:**
- `landchain-contracts` (branch `feature/E10-minimal-chain`, not committed):
  - `TitleRegistry`: `submitApplication(parcelId, lats, lngs, recordHash)`; `Parcel` = id, status, owner, tokenId,
    recordHash, timestamps; `rejectApplication(appId)` / `rejectTransfer(transferId)` without reason; no fee checks;
    `getDocs`, `setFeeLedger` and the `Interest` enum removed. `FeeLedger.sol` deleted.
  - `scripts/record.js`: the canonical record and its hash (keys sorted, no spaces, UTF-8, random 16-byte salt).
  - Seed writes `shared/demo-records.local.json` (records + fee receipts) for the backend. Random salts, so a reseed
    never picks up receipts from an earlier demo world. One chain run is now 45 blocks instead of 87.
  - Tests: 18 passing (new: record hash stored and checkable, nothing else on chain, missing hash refused).
- `landchain-backend` (working tree, on top of the E4 WIP; not committed):
  - `registry/records.py` + `ParcelRecord` model (migration `registry.0002`): the record is stored when the citizen
    applies; the indexer copies its details and documents onto the parcel by `recordHash`. `Parcel.record_hash`.
    Parcel detail has `record: {hash, stored, matches}` so anyone can see the stored record still matches the chain.
  - Fees off chain (migration `fees.0002`): `Payment` is the registrar's own record keyed by record hash, with the
    receipt number; `PaymentReceipt` and the FeeLedger indexer code removed. `POST /parcels/{id}/payments` answers
    `201 {payment}` with no transaction. Approval is refused by the backend until the fees exist (`422 FEES_MISSING`,
    same sentences as before); a reused receipt is `409 CONFLICT`.
  - Rejection reasons: kept in `OfficerAction`, copied to the application/transfer by the indexer, sent to the
    applicant; public history and activity say only "Rejected by the registrar".
  - `seed_demo_users` imports the demo records and receipts; `sync_contracts` copies the records file.
  - `docs/api-spec.md` updated (6.1, 6.4, 6.5, 7.1, 7.2, 9.7, 9.8, 10.1, 10.2, 11, 12, 16).
  - Tests: 91 passing on a fresh chain (new: the Python record hash equals the JS one byte for byte).
- `landchain-web` (branch `feature/E10-minimal-chain`, not committed): `recordPayment` calls the API directly;
  title page shows the record-hash check; texts no longer say fees or details are on chain; generated ABIs refreshed.
  End-to-end 5/5 against the E10 stack.

**Open:**
- Commit and open PRs (three repos), after review.
- `DOCS.md` "Interfaces" still describes `PaymentReceipt` keyed by intent; AGENTS.md says only the issue may change
  DOCS.md, so it was left for the owner.
- `docs/api-spec.html` is a generated copy of the spec and is now stale; no build script for it is in the repo.
- Migration ownership: `registry.0002` (C) and `fees.0002` (D/C) were written here for E10; tell the app owners.
- Any deployed chain (Sepolia) needs the new contracts and a fresh index; old payments are dropped by `fees.0002`.
