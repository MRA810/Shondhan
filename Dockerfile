# Shondhan: one image with the website, the API and the buffalo_l face AI.
#   docker compose up --build          (on your computer, see README "Run with Docker")
#   Railway builds this file by itself (see railway.json and README "Deploy on Railway")

# ---------- 1. the website (React), built once and copied into the final image ----------
FROM node:22-alpine AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- 2. the face models: only buffalo_l's detector + recognizer (~190 MB) ----------
# NON-COMMERCIAL licence (InsightFace). See README, "Why buffalo_l, and its licence".
FROM python:3.12-slim AS models
COPY docker/fetch_buffalo.py /tmp/fetch_buffalo.py
RUN python /tmp/fetch_buffalo.py /models

# ---------- 3. the app ----------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_DEBUG=0 \
    FACE_MATCHING=on \
    FACE_MODEL=buffalo_l \
    FACE_PRELOAD=1 \
    FACE_THREADS=2 \
    OMP_NUM_THREADS=2 \
    PRIVATE_MEDIA_ROOT=/data/private_media \
    PORT=8000

# libglib: needed by OpenCV for image decoding on slim images
RUN apt-get update \
 && apt-get install -y --no-install-recommends libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1000 app

WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt

COPY backend/ ./
COPY --from=web /app/frontend/dist /app/frontend/dist
COPY --from=models /models /app/backend/face_models
COPY docker/entrypoint.sh /usr/local/bin/shondhan-start
RUN chmod +x /usr/local/bin/shondhan-start \
 && DJANGO_SECRET_KEY=build-only python manage.py collectstatic --no-input -v 0 \
 && mkdir -p /data/private_media \
 && chown -R app:app /data /app/backend/staticfiles

# Photos of missing / found people are written to /data/private_media. Mount a volume at /data so they survive
# restarts and updates (docker-compose.yml does; on Railway add a volume with mount path /data).
# No VOLUME line here: Railway does not allow it.
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/api/health/', timeout=4)" || exit 1

ENTRYPOINT ["shondhan-start"]
