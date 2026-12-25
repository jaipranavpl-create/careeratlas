# CareerAtlas: API + static frontend in one image (alternative to render.yaml's native Python
# runtime; works on Render "Docker" services, Fly.io, Cloud Run, a VPS, ...).
# Build:  docker build -t careeratlas .
# Run:    docker run --rm -p 10000:10000 --env-file backend/.env careeratlas
# NOTE: not built during this release (Docker is not installed on the build machine); see
# FINAL_LAUNCH_REPORT.md. The native-runtime path in render.yaml is the tested one.
FROM python:3.13.9-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production \
    PORT=10000

WORKDIR /srv/careeratlas

# Dependencies first for layer caching. psycopg[binary] and scikit-learn ship manylinux wheels,
# so no compiler is needed.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

# Application code: backend + the static frontend it serves from the parent directory
COPY backend/app backend/app
COPY backend/migrations backend/migrations
COPY backend/alembic.ini backend/alembic.ini
COPY backend/scripts backend/scripts
# the education-to-career knowledge base, imported at start-up
COPY backend/data backend/data
COPY index.html styles.css data.js app.js views.js ./
COPY assets assets

RUN useradd --create-home --uid 10001 careeratlas \
 && chown -R careeratlas /srv/careeratlas
USER careeratlas

EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','10000'), timeout=4)"

WORKDIR /srv/careeratlas/backend
CMD ["sh", "-c", "python -m alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
