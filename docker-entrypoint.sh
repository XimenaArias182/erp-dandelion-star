#!/bin/sh
set -e

if [ "$1" = "celery" ]; then
    echo "==> [entrypoint] Iniciando proceso Celery: $@"
    exec "$@"
fi

echo "==> [entrypoint] Ejecutando migraciones en segundo plano..."
(python manage.py migrate --noinput || true) &

echo "==> [entrypoint] Iniciando Gunicorn en puerto ${PORT:-8000}..."
exec gunicorn core.wsgi \
    --bind 0.0.0.0:${PORT:-8000} \
    --workers 1 \
    --threads 4 \
    --timeout 120 \
    --log-file - \
    --access-logfile -