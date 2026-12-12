#!/bin/sh
# Arranque del contenedor: aplica migraciones y luego ejecuta el comando (Gunicorn).
set -e

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "Aplicando migraciones..."
    python manage.py migrate --noinput
fi

exec "$@"
