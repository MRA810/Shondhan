#!/bin/sh
# Start-up for the Shondhan container (Docker Compose, Railway, any Docker host).
#   1. make sure the photo folder exists and belongs to the app user (Railway volumes are mounted as root)
#   2. as the app user: update the database, optionally add the demo accounts, start the web server
set -eu
cd /app/backend

MEDIA_DIR="${PRIVATE_MEDIA_ROOT:-/data/private_media}"

if [ "$(id -u)" = "0" ]; then
    mkdir -p "$MEDIA_DIR"
    # only walk the folder when it is not ours yet (a big volume makes chown -R slow)
    [ "$(stat -c %U "$MEDIA_DIR")" = "app" ] || chown -R app:app "$MEDIA_DIR"
    exec setpriv --reuid=app --regid=app --init-groups "$0" "$@"
fi

echo "[shondhan] database migrations..."
python manage.py migrate --no-input

if [ "${SEED_DEMO:-0}" = "1" ]; then
    echo "[shondhan] demo accounts (skipped when they exist)..."
    python manage.py seed_demo
fi

if [ "$#" -gt 0 ]; then  # e.g. docker compose run web python manage.py createsuperuser
    exec "$@"
fi

echo "[shondhan] starting on port ${PORT:-8000} (face engine: ${FACE_MODEL:-buffalo_l})"
# One worker process = one copy of the face models in memory; threads handle the requests in parallel.
exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-1}" --worker-class gthread --threads "${GUNICORN_THREADS:-4}" \
    --timeout 120 --graceful-timeout 30 --keep-alive 5 \
    --access-logfile - --error-logfile -
