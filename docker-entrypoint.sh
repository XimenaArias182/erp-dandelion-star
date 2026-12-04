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

echo "==> [entrypoint] Iniciando Gunicorn..."
exec gunicorn core.wsgi \
    --bind 0.0.0.0:${PORT:-8000} \
    --workers 1 \
    --threads 4 \
    --timeout 120 \
    --log-file - \
    --access-logfile -
