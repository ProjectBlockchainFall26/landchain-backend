# Deploying landchain-backend (DigitalOcean + Docker + Caddy)

This follows the team handbook (Doc 1: System Architecture). The droplet runs the backend as Docker Compose
containers behind Caddy; Cloudflare sits in front; Supabase and Sepolia are hosted services.

```
Browser / Capacitor app
   │ https://api.<domain>/api/v1/…
   ▼
Cloudflare (DNS, proxy, WAF; SSL mode Full (strict))
   │ :443
   ▼
Droplet ── firewall: 22, 80, 443 only
   caddy        :80/:443   TLS certificate (Let's Encrypt, auto-renewed), static files, reverse proxy
     └─► api    :8000      Gunicorn + Django (private Docker network, never published)
   migrate      one-shot   migrate + collectstatic on every deploy
   worker       Celery default queue (notifications relay)
   signer       Celery, one queue per role wallet, concurrency 1 (nonce ordering)
   beat         indexer tick, intent watcher, signer health, document cleanup
   redis        Celery broker + Django cache (rate limits, idempotency)
        │
        ├─► Supabase Postgres (session pooler) + Storage
        └─► Sepolia RPC (Alchemy / Infura)
```

Files: `Dockerfile`, `docker-compose.prod.yml`, `Caddyfile`, `.env.production.example`, `scripts/deploy.sh`.
`docker-compose.yml` is the local development stack only.

## 1. One-time setup

**Droplet.** Ubuntu LTS, 1 GB RAM is enough ($6/month), in the region nearest the Supabase project.
Done on the current droplet (139.59.183.58): Docker Engine + compose plugin (`curl -fsSL https://get.docker.com | sh`),
a 2 GB swap file, a `deploy` user in the `docker` group, `/opt/landchain`, and the firewall:

```bash
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp && ufw allow 443/udp && ufw enable
```

Docker publishes ports past `ufw`, which is why only Caddy publishes any. For extra safety, use a DigitalOcean
Cloud Firewall that admits 80/443 only from Cloudflare's ranges (https://www.cloudflare.com/ips/).

**Cloudflare DNS.** `A api.<domain> → droplet IP`, proxied (orange cloud). SSL/TLS mode **Full (strict)**.
Caddy gets its certificate with the HTTP-01 challenge on port 80, which passes through Cloudflare's proxy. If the
first issuance fails, set the record to DNS-only (grey cloud) until Caddy logs `certificate obtained`, then
turn the proxy back on. (Alternative: a Cloudflare Origin Certificate mounted into Caddy with a `tls` line.)

**Supabase.** Task A1's SQL (`scripts/supabase/`) has created the `landchain` schema, PostGIS and the
`parcel-documents` bucket. Use the **session pooler** connection string (IPv4); the direct connection needs IPv6.

**Secrets.** `/opt/landchain/.env` (owner `deploy`, mode 600) starts as a copy of `.env.production.example` with the
Django secret key and IP salt already generated. Fill in the domain, Supabase, RPC and signer values with
`sudo -u deploy nano /opt/landchain/.env`. No git checkout is needed on the server.

Contracts: commit the Sepolia ABIs + `deployments.json` to `contracts/` (`python manage.py sync_contracts`) so they
are baked into the image, or set the `*_ADDRESS` and `START_BLOCK` overrides in `.env`.

## 2. Deploy and update (GitHub Actions)

`.github/workflows/deploy.yml` deploys on every push to `production` (and from **Actions → Deploy → Run
workflow**):

1. **checks**: the CI workflow (ruff, Django checks, migrations check, pytest, Docker build).
2. **build**: builds the image on GitHub's runners and pushes `ghcr.io/projectblockchainfall26/landchain-backend`
   tagged with the commit SHA and `production`. The droplet never builds; it is too small to compile GDAL.
3. **deploy**: SSHes in as `deploy`, copies `docker-compose.prod.yml`, `Caddyfile` and `scripts/deploy.sh` to
   `/opt/landchain`, logs in to GHCR with the job token, then runs `scripts/deploy.sh --pull`: pull, `migrate` +
   `collectstatic`, restart, health check through the local Caddy, prune old images. The live image tag is
   written to `API_IMAGE` in the server's `.env`.

Repository secrets used: `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` (a key used only by CI, authorised for
`deploy` only), `DEPLOY_KNOWN_HOSTS`. The app's own secrets live only in `/opt/landchain/.env` on the droplet,
never in GitHub.

By hand on the droplet: `cd /opt/landchain && API_IMAGE=ghcr.io/projectblockchainfall26/landchain-backend:<sha>
./scripts/deploy.sh --pull`.

First deploy only, create an admin for `/django-admin/`:
`docker compose -f docker-compose.prod.yml exec api python manage.py createsuperuser`.

**Droplet size.** The current droplet has 512 MB RAM plus a 2 GB swap file, and its `.env` uses
`WEB_CONCURRENCY=1`, `WORKER_POOL=solo` and `WORKER_CONCURRENCY=1`. Resize to 1 GB before real use, then set them
back to 2 / prefork / 2.

## 3. Operating

| Task | Command (prefix `docker compose -f docker-compose.prod.yml`) |
|---|---|
| Status | `ps` |
| Logs | `logs -f --tail 100 api` (or `caddy`, `worker`, `signer`, `beat`, `migrate`) |
| Django shell | `exec api python manage.py shell` |
| Signer balances | `exec api python manage.py check_signers` |
| Resync the indexer | `POST /api/v1/admin/indexer/resync` as an admin |
| Roll back | `API_IMAGE=ghcr.io/projectblockchainfall26/landchain-backend:<older sha> ./scripts/deploy.sh --pull` (migrations are not reversed) |

Logs rotate at 10 MB × 5 per container. Certificates live in the `caddy_data` volume. Don't delete it, or Let's
Encrypt rate limits may apply on the next start.

## 4. Try the production stack locally

```bash
docker compose --profile proxy up        # dev stack with Caddy in front: https://localhost/api/v1/health
```

## Checklist before the first production deploy

- `DJANGO_DEBUG=false`, `DEV_AUTH=false`, `DEMO_MODE=false`, `CHAIN_ALLOW_UNLOCKED_SIGNING=false`
- `BEHIND_PROXY=true`, `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` use the API domain
- `CORS_ALLOWED_ORIGINS` lists the production web app and the Capacitor origins
- Signer wallets funded with Sepolia ETH (`check_signers`; alert below 0.05 ETH)
- `docker compose -f docker-compose.prod.yml exec api python manage.py check --deploy` shows nothing unexpected
