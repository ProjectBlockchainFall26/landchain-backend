# Django API image, used by the api, worker, signer and beat containers (Doc 1: "Django + DRF API container").
# Production (default):  docker build -t landchain-backend .
# Local development:     docker build --build-arg REQUIREMENTS=requirements-dev.txt .  (docker-compose.yml does this)
# GDAL/GEOS/PROJ are installed so GeoDjango + PostGIS work (task C2).

# ---- build stage: compile wheels into a virtualenv
FROM python:3.12-slim AS build
ARG REQUIREMENTS=requirements.txt
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential libgdal-dev libgeos-dev libproj-dev \
 && rm -rf /var/lib/apt/lists/*
RUN python -m venv /venv
ENV PATH=/venv/bin:$PATH
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r ${REQUIREMENTS}

# ---- runtime stage: only the shared libraries, no compiler
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH=/venv/bin:$PATH
WORKDIR /app

RUN apt-get update \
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
