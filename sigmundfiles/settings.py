import os
import sys
from pathlib import Path
import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Lee el archivo .env de la raíz del proyecto. Las variables que ya existan
# en el entorno (por ejemplo, las del servidor de producción) tienen prioridad.
load_dotenv(BASE_DIR / '.env')


def env_list(name, default=''):
    """Convierte 'a, b, c' en ['a', 'b', 'c']."""
    return [item.strip() for item in os.environ.get(name, default).split(',') if item.strip()]


SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    raise ImproperlyConfigured('Falta la variable de entorno SECRET_KEY (ver .env.example).')

DEBUG = os.environ.get('DEBUG', 'False').strip().lower() in ('1', 'true', 'yes', 'on')

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1' if DEBUG else '')
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')

# Render define RENDER_EXTERNAL_HOSTNAME (p. ej. sigmundfiles.onrender.com).
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS.append(f'https://{RENDER_EXTERNAL_HOSTNAME}')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'simple_history',
    'accounts',
    'patients',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'simple_history.middleware.HistoryRequestMiddleware',
]

ROOT_URLCONF = 'sigmundfiles.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounts.context_processors.navigation',
            ],
        },
    },
]

WSGI_APPLICATION = 'sigmundfiles.wsgi.application'

if not os.environ.get('DATABASE_URL'):
    raise ImproperlyConfigured(
        'Falta la variable de entorno DATABASE_URL (ver .env.example). '
        'Para desarrollo local sin servidor puedes usar sqlite:///db.sqlite3'
    )

DATABASES = {
    'default': dj_database_url.config(conn_max_age=600)
}

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# El psicólogo ES el usuario de autenticación: login, request.user y permisos.
AUTH_USER_MODEL = 'accounts.Psychologist'

LANGUAGE_CODE = 'es-mx'
TIME_ZONE = 'America/Mexico_City'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# ---------- Archivos subidos ----------
# Con las credenciales de Cloudinary, las imágenes se guardan ahí como privadas
# (ver sigmundfiles/media_storage.py). Sin ellas (desarrollo sin red, pruebas) van a MEDIA_ROOT.
CLOUDINARY = {
    'cloud_name': os.environ.get('CLOUDINARY_CLOUD_NAME', ''),
    'api_key': os.environ.get('CLOUDINARY_API_KEY', ''),
    'api_secret': os.environ.get('CLOUDINARY_API_SECRET', ''),
    'folder': os.environ.get('CLOUDINARY_FOLDER', 'sigmundfiles'),
    'url_ttl': int(os.environ.get('CLOUDINARY_URL_TTL', '3600')),
}
MANAGE_COMMAND = sys.argv[1] if len(sys.argv) > 1 and sys.argv[0].endswith('manage.py') else ''
RUNNING_TESTS = MANAGE_COMMAND == 'test'  # las pruebas nunca suben a Cloudinary
# collectstatic corre al construir la imagen de Docker, sin secretos, y solo toca los estáticos.
WITHOUT_MEDIA = RUNNING_TESTS or MANAGE_COMMAND == 'collectstatic'
USE_CLOUDINARY = all(CLOUDINARY[k] for k in ('cloud_name', 'api_key', 'api_secret')) and not WITHOUT_MEDIA
if USE_CLOUDINARY and not CLOUDINARY['api_key'].isdigit():
    # La API key de Cloudinary es numérica. Si no lo es, casi siempre es la API secret pegada
    # en el lugar equivocado; Cloudinary respondería con un error que la incluye en el log.
    raise ImproperlyConfigured(
        'CLOUDINARY_API_KEY debe ser la API key numérica (Settings > API Keys), no la API secret.'
    )
if not DEBUG and not USE_CLOUDINARY and not WITHOUT_MEDIA:
    raise ImproperlyConfigured(
        'Faltan CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY o CLOUDINARY_API_SECRET: '
        'en producción el disco del servidor se borra en cada despliegue.'
    )

STORAGES = {
    'default': {'BACKEND': (
        'sigmundfiles.media_storage.PrivateCloudinaryStorage' if USE_CLOUDINARY
        else 'django.core.files.storage.FileSystemStorage'
    )},
    # Comprime y versiona los estáticos (nombre con hash) para servirlos con WhiteNoise.
    # Tolera referencias a archivos inexistentes (ver sigmundfiles/storage.py).
    'staticfiles': {'BACKEND': 'sigmundfiles.storage.TolerantStaticFilesStorage'},
}

MEDIA_URL = '/media/'
MEDIA_ROOT = os.environ.get('MEDIA_ROOT', os.path.join(BASE_DIR, 'media'))

# ---------- Producción (detrás del proxy HTTPS de Render) ----------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = 'same-origin'
    # Empieza en 0 y súbelo (p. ej. 31536000) cuando confirmes que todo va por HTTPS.
    SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', '0'))

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': os.environ.get('LOG_LEVEL', 'INFO')},
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'