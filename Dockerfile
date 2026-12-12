# syntax=docker/dockerfile:1
# Imagen de producción de SigmundFiles (Django + Gunicorn + WhiteNoise).
# Probada para Render.com, pero funciona en cualquier host que ejecute contenedores.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Datos de NLTK descargados en la imagen: las notas no dependen de internet.
    NLTK_DATA=/usr/share/nltk_data \
    # Matplotlib necesita un directorio de caché escribible para el usuario sin privilegios.
    MPLCONFIGDIR=/tmp/matplotlib \
    PORT=8000

WORKDIR /app

# Dependencias primero, para aprovechar la caché de capas.
COPY requirements.txt .
RUN pip install -r requirements.txt \
    && python -m nltk.downloader -d "$NLTK_DATA" punkt stopwords

COPY . .

# collectstatic carga settings.py, que exige estas variables. Los valores de
# build son ficticios y solo existen durante este paso; no quedan en la imagen.
RUN SECRET_KEY=build-only-not-secret \
    DATABASE_URL=sqlite:////tmp/build.sqlite3 \
    DEBUG=False \
    python manage.py collectstatic --noinput

# Usuario sin privilegios. MEDIA_ROOT por defecto es /app/media.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/media \
    && chown -R app:app /app/media \
    && chmod +x /app/docker/entrypoint.sh
USER app

EXPOSE 8000

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["sh", "-c", "gunicorn sigmundfiles.wsgi:application --bind 0.0.0.0:${PORT} --workers ${WEB_CONCURRENCY:-2} --timeout ${GUNICORN_TIMEOUT:-120} --access-logfile - --error-logfile -"]
