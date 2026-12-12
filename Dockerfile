# syntax=docker/dockerfile:1
# Imagen de producción de SigmundFiles (Django + Gunicorn + WhiteNoise).
# Probada para Render.com, pero funciona en cualquier host que ejecute contenedores.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000

WORKDIR /app

# Pango y HarfBuzz para WeasyPrint (exportación del expediente a PDF). Las fuentes de marca
# vienen de static/fonts; DejaVu solo cubre caracteres que Inter/Newsreader no tengan.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Dependencias primero, para aprovechar la caché de capas.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# collectstatic carga settings.py, que exige estas variables. Los valores de
# build son ficticios y solo existen durante este paso; no quedan en la imagen.
# BUILD_PHASE=1 exime únicamente la exigencia de credenciales de Cloudinary.
RUN BUILD_PHASE=1 \
    SECRET_KEY=build-only-not-secret \
    DATABASE_URL=sqlite:////tmp/build.sqlite3 \
    DEBUG=False \
    python manage.py collectstatic --noinput

# Usuario sin privilegios. /app/media solo se usa sin Cloudinary (desarrollo con DEBUG=True).
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/media \
    && chown -R app:app /app/media \
    && chmod +x /app/docker/entrypoint.sh
USER app

EXPOSE 8000

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["sh", "-c", "gunicorn sigmundfiles.wsgi:application --bind 0.0.0.0:${PORT} --workers ${WEB_CONCURRENCY:-2} --timeout ${GUNICORN_TIMEOUT:-120} --access-logfile - --error-logfile -"]
