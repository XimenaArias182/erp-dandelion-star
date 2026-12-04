#!/bin/sh
set -e

if [ "$1" = "celery" ]; then
    echo "==> [entrypoint] Iniciando proceso Celery: $@"
    exec "$@"
fi

echo "==> [entrypoint] Ejecutando migraciones de base de datos..."
python manage.py migrate --noinput

echo "==> [entrypoint] Recolectando archivos estaticos..."
python manage.py collectstatic --noinput

if [ "$RUN_CELERY_EMBEDDED" = "true" ] || [ "$RUN_CELERY_EMBEDDED" = "True" ]; then
    echo "==> [entrypoint] Iniciando Celery Worker + Beat embebidos..."
    celery -A core worker -B -l info -Q erp_django --concurrency=1 &
fi

echo "==> [entrypoint] Iniciando Gunicorn..."
exec gunicorn core.wsgi \
    --bind 0.0.0.0:${PORT:-8000} \
    --workers 2 \
    --timeout 120 \
    --log-file - \
    --access-logfile -
