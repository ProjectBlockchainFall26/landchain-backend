# Django API image, used by the api, worker, signer and beat containers (Doc 1: "Django + DRF API container").
# Production (default):  docker build -t landchain-backend .
# Local development:     docker build --build-arg REQUIREMENTS=requirements-dev.txt .  (docker-compose.yml does this)
# GDAL/GEOS/PROJ runtime libraries are installed in the final stage so GeoDjango + PostGIS work (task C2).

# ---- build stage: install wheels into a virtualenv
# No apt packages here: every dependency (shapely, pyproj, psycopg[binary], web3's ckzg/cytoolz, ...) ships prebuilt
# wheels for amd64 and arm64 on Python 3.12, and nothing compiles against GDAL. The GDAL/GEOS/PROJ -dev packages
# and build-essential used to add ~190 MB of downloads and made cold builds take 10+ minutes.
FROM python:3.12-slim AS build
ARG REQUIREMENTS=requirements.txt
RUN python -m venv /venv
ENV PATH=/venv/bin:$PATH
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r ${REQUIREMENTS}

# ---- runtime stage: only the shared libraries, no compiler
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH=/venv/bin:$PATH
WORKDIR /app

# Debian over HTTPS: plain-HTTP mirror traffic is cached or rewritten by some networks (hash mismatches, 403s).
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update \
 && apt-get install -y --no-install-recommends gdal-bin \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1000 app

COPY --from=build /venv /venv
COPY --chown=app:app . .
# var/ holds the local document vault (dev only) and staticfiles/ is filled by collectstatic at deploy time.
RUN mkdir -p /app/var /app/staticfiles && chown app:app /app/var /app/staticfiles

USER app
EXPOSE 8000
# gthread workers: ?wait=true officer endpoints block for up to 30 s, so a sync worker would stall everyone else.
# WEB_CONCURRENCY (gunicorn reads it) sets the worker count; 2 suits a 1 GB droplet.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", \
     "--worker-class", "gthread", "--threads", "4", "--timeout", "60", \
     "--max-requests", "1000", "--max-requests-jitter", "100", \
     "--access-logfile", "-"]
