import os
from urllib.parse import urlsplit
import sys
from datetime import timedelta
from pathlib import Path
import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from csp.constants import NONCE, NONE, SELF
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Lee el archivo .env de la raíz del proyecto. Las variables que ya existan
# en el entorno (por ejemplo, las del servidor de producción) tienen prioridad.
load_dotenv(BASE_DIR / '.env')


def env_list(name, default=''):
    """Convierte 'a, b, c' en ['a', 'b', 'c']."""
    return [item.strip() for item in os.environ.get(name, default).split(',') if item.strip()]


# Subcomando de manage.py en curso ('' si arranca Gunicorn u otro proceso).
MANAGE_COMMAND = sys.argv[1] if len(sys.argv) > 1 and os.path.basename(sys.argv[0]) == 'manage.py' else ''
# Las pruebas usan SQLite en memoria y nunca suben a Cloudinary (ver más abajo).
RUNNING_TESTS = MANAGE_COMMAND == 'test'

SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY and RUNNING_TESTS:
    SECRET_KEY = 'solo-para-pruebas-no-es-secreta'  # CI no tiene .env
if not SECRET_KEY:
    raise ImproperlyConfigured('Falta la variable de entorno SECRET_KEY (ver .env.example).')

def env_bool(name, default='False'):
    return os.environ.get(name, default).strip().lower() in ('1', 'true', 'yes', 'on')


DEBUG = env_bool('DEBUG')
# /admin/ solo existe si se pide explícitamente (T16): no hay modelos registrados y es superficie de ataque.
ADMIN_ENABLED = env_bool('ADMIN_ENABLED')

# URL pública del sitio, sin barra final (en producción, https://freudnote.com). La usan canonical,
# Open Graph, robots.txt y sitemap.xml. Al cambiar de dominio basta con cambiar esta variable.
SITE_URL = os.environ.get('SITE_URL', '').strip().rstrip('/')
if SITE_URL and not SITE_URL.startswith(('https://', 'http://')):
    raise ImproperlyConfigured('SITE_URL debe empezar con https:// (p. ej. https://freudnote.com).')
# Dominio propio: con True, cualquier otro host (www.freudnote.com, *.onrender.com) redirige con 301 a SITE_URL.
# Apagado por defecto; ver docs/DOMINIO.md. /healthz queda fuera de la redirección.
CANONICAL_HOST_REDIRECT = env_bool('CANONICAL_HOST_REDIRECT')
if CANONICAL_HOST_REDIRECT and not SITE_URL:
    raise ImproperlyConfigured('CANONICAL_HOST_REDIRECT=True requiere SITE_URL.')

# Códigos de verificación de buscadores (opcionales). Si existen, la landing imprime su meta tag.
GOOGLE_SITE_VERIFICATION = os.environ.get('GOOGLE_SITE_VERIFICATION', '').strip()
BING_SITE_VERIFICATION = os.environ.get('BING_SITE_VERIFICATION', '').strip()
if RUNNING_TESTS:
    SITE_URL = 'https://sitio.example.test'
    GOOGLE_SITE_VERIFICATION = BING_SITE_VERIFICATION = ''
    CANONICAL_HOST_REDIRECT = False  # nunca la del .env: las pruebas no dependen del entorno

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1' if DEBUG else '')
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')

# El host de SITE_URL siempre se acepta: basta con SITE_URL para servir el dominio propio aunque
# ALLOWED_HOSTS no se haya configurado (sin esto, el dominio respondía con error).
if SITE_URL:
    _site_host = urlsplit(SITE_URL).hostname
    if _site_host and _site_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_site_host)
    if SITE_URL not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(SITE_URL)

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
    'axes',
    'django_otp',
    'django_otp.plugins.otp_totp',
    'csp',
    'accounts',
    'patients',
    'seo',
    'django.contrib.sitemaps',
]

MIDDLEWARE = [
    # Primero: /healthz responde 200 sin validar host, sin HTTPS forzado y sin base de datos.
    'seo.middleware.HealthCheckMiddleware',
    # Antes de SecurityMiddleware: un solo salto de http://host-viejo a https://dominio-canónico.
    'seo.middleware.CanonicalHostMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'csp.middleware.CSPMiddleware',
    'sigmundfiles.middleware.OcrWorkerCSPMiddleware',
    'sigmundfiles.middleware.PermissionsPolicyMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    # noindex central (después de WhiteNoise para no tocar los estáticos).
    'seo.middleware.NoIndexMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    # Antes de usar la app: aceptar el aviso de privacidad vigente y, con REQUIRE_2FA=True, tener
    # la verificación en dos pasos activa (accounts/middleware.py). El orden importa.
    'accounts.middleware.LegalAcceptanceMiddleware',
    'accounts.middleware.RequireTwoFactorMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'simple_history.middleware.HistoryRequestMiddleware',
    # Último: convierte un intento de login bloqueado en la respuesta de accounts.security.
    'axes.middleware.AxesMiddleware',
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
                'seo.context_processors.site',
            ],
        },
    },
]

WSGI_APPLICATION = 'sigmundfiles.wsgi.application'

if RUNNING_TESTS:
    # Las pruebas NUNCA tocan la base real: SQLite en memoria, se ignore lo que diga DATABASE_URL.
    # (Django crea la base de pruebas en memoria cuando el motor es SQLite.)
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
else:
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

# ---------- Límite de intentos de inicio de sesión (django-axes) ----------
# AxesStandaloneBackend va primero: rechaza el intento si la IP o el correo están bloqueados.
AUTHENTICATION_BACKENDS = [
    'axes.backends.AxesStandaloneBackend',
    'django.contrib.auth.backends.ModelBackend',
]
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
# Cada lista es un criterio independiente: 5 fallos desde una IP, o 5 fallos contra un correo
# (desde cualquier IP), bloquean ese criterio 15 minutos.
AXES_LOCKOUT_PARAMETERS = ['ip_address', 'username']
AXES_RESET_ON_SUCCESS = True
# Historial de intentos fallidos para "Actividad de la cuenta" (AccessAttempt se reinicia al entrar).
AXES_ENABLE_ACCESS_FAILURE_LOG = True
AXES_USERNAME_CALLABLE = 'accounts.security.login_username'
AXES_LOCKOUT_CALLABLE = 'accounts.security.lockout_response'
# IP del cliente: detrás del proxy de Render llega en X-Forwarded-For. TRUSTED_PROXY_COUNT es el
# número de proxies de confianza delante de la app (0 = conexión directa, como en desarrollo).
# Se cuenta desde la derecha: lo que está más a la izquierda lo escribe el cliente y se puede falsificar.
TRUSTED_PROXY_COUNT = int(os.environ.get('TRUSTED_PROXY_COUNT', '0' if DEBUG else '1'))
AXES_CLIENT_IP_CALLABLE = 'accounts.security.client_ip'
if RUNNING_TESTS:
    # Client.login() de las pruebas no pasa `request`, que Axes exige; las pruebas del límite
    # (accounts/tests/test_security.py) vuelven a activar el backend con override_settings.
    AUTHENTICATION_BACKENDS = ['django.contrib.auth.backends.ModelBackend']
    SILENCED_SYSTEM_CHECKS = ['axes.W003']

# ---------- Verificación en dos pasos (TOTP, django-otp) ----------
# True: toda cuenta debe activar la verificación en dos pasos antes de abrir cualquier expediente.
REQUIRE_2FA = env_bool('REQUIRE_2FA')
OTP_TOTP_ISSUER = 'FreudNote'
TWO_FACTOR_LOGIN_TIMEOUT = 5 * 60  # segundos para escribir el código tras la contraseña

# ---------- Recuperación de contraseña ----------
# Enlace de un solo uso (deja de valer al cambiar la contraseña) que caduca en 1 hora.
PASSWORD_RESET_TIMEOUT = 60 * 60
# El proveedor de correo tiene cuota diaria (Resend gratis: 100 al día): nadie debe poder agotarla.
PASSWORD_RESET_LIMIT_PER_EMAIL = 3   # solicitudes por correo y hora
PASSWORD_RESET_LIMIT_PER_IP = 10     # solicitudes por IP y hora
# Verificación del correo al registrarse: enlace de un solo uso válido 24 h (accounts/verification.py).
EMAIL_VERIFICATION_TIMEOUT = 24 * 60 * 60
EMAIL_VERIFICATION_LIMIT_PER_EMAIL = 3  # envíos por correo y hora (registro incluido)
EMAIL_VERIFICATION_LIMIT_PER_IP = 10    # envíos por IP y hora

# ---------- Sesión: se cierra tras 30 minutos sin actividad ----------
# Cada petición renueva el plazo; el aviso previo lo da static/js/session-timeout.js.
SESSION_COOKIE_AGE = 30 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'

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
    'url_ttl': int(os.environ.get('CLOUDINARY_URL_TTL', '300')),
}
# BUILD_PHASE=1 solo lo define el Dockerfile para collectstatic: ese paso corre sin secretos
# y solo toca los estáticos. Exime únicamente la exigencia de Cloudinary.
BUILD_PHASE = os.environ.get('BUILD_PHASE') == '1'
WITHOUT_MEDIA = RUNNING_TESTS or BUILD_PHASE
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

if RUNNING_TESTS:
    # Sin collectstatic no hay manifiesto; en pruebas basta el storage simple.
    STORAGES['staticfiles'] = {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}

MEDIA_URL = '/media/'
MEDIA_ROOT = os.environ.get('MEDIA_ROOT', os.path.join(BASE_DIR, 'media'))
if RUNNING_TESTS:
    # Los archivos que suban las pruebas van a una carpeta temporal, nunca a media/ ni a Cloudinary.
    import tempfile
    MEDIA_ROOT = tempfile.mkdtemp(prefix='sf-test-media-')

# ---------- Cabeceras de seguridad (T22) ----------
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'

# CSP estricta: todo se sirve desde el propio dominio (DESIGN.md › Privacidad), sin JS ni CSS en
# línea. Las imágenes subidas llegan de Cloudinary: la URL firmada es de api.cloudinary.com y la
# entrega final de res.cloudinary.com. blob: es la vista previa local de una foto antes de subirla.
CONTENT_SECURITY_POLICY = {
    'DIRECTIVES': {
        'default-src': [SELF],
        # NONCE: solo entra en la cabecera si la página lo usa (hoy, el JSON-LD de la landing).
        'script-src': [SELF, NONCE],
        'style-src': [SELF],
        'img-src': [SELF, 'blob:', 'https://res.cloudinary.com', 'https://api.cloudinary.com'],
        'font-src': [SELF],
        'connect-src': [SELF],
        'manifest-src': [SELF],
        'object-src': [NONE],
        'base-uri': [NONE],
        'form-action': [SELF],
        'frame-ancestors': [NONE],
    },
}
# Solo el dictado de notas usa el micrófono, y solo desde el propio sitio.
PERMISSIONS_POLICY = {
    'microphone': '(self)',
    'camera': '()',
    'geolocation': '()',
    'payment': '()',
    'usb': '()',
}

# ---------- Análisis de patrones (patients/analysis) ----------
# Cambio relativo entre la mitad reciente y la anterior de las sesiones a partir del cual un
# término se marca «en aumento» o «a la baja» (0.3 = 30 %). Por debajo, «estable».
ANALYSIS_TREND_THRESHOLD = float(os.environ.get('ANALYSIS_TREND_THRESHOLD', '0.3'))
ANALYSIS_MAX_ITEMS = 15     # burbujas y filas del mapa de calor
ANALYSIS_MIN_NOTES = 3      # con menos notas se muestra un estado vacío

# ---------- Correo ----------
# SMTP por variables de entorno: Resend (smtp.resend.com, puerto 2587 con STARTTLS, usuario «resend» y
# una API key como contraseña). El plan gratis de Render bloquea los puertos 25, 465 y 587: por eso
# 2587. El dominio freudnote.com está verificado en Resend (SPF y DKIM). EMAIL_BACKEND es opcional:
# en desarrollo, 'django.core.mail.backends.console.EmailBackend' imprime los correos en la terminal.
# Si falta alguna variable, la app arranca igual: accounts.mail registra el error y no envía.
EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND') or 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
try:
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', ''))
except ValueError:
    EMAIL_PORT = None
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', 'True')
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
# Remitente único de todos los correos; debe ser del dominio verificado en Resend.
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', '')
SERVER_EMAIL = DEFAULT_FROM_EMAIL
EMAIL_TIMEOUT = 10
# Los correos de la app se envían en segundo plano: el tiempo de respuesta no revela si una
# cuenta existe (recuperación de contraseña). En pruebas, en línea para poder comprobarlos.
EMAIL_ASYNC = not RUNNING_TESTS
# Nombres (nunca valores) de las variables que faltan para enviar por SMTP.
EMAIL_MISSING_SETTINGS = [
    name for name, value in (
        ('EMAIL_HOST', EMAIL_HOST), ('EMAIL_PORT', EMAIL_PORT), ('EMAIL_HOST_USER', EMAIL_HOST_USER),
        ('EMAIL_HOST_PASSWORD', EMAIL_HOST_PASSWORD), ('DEFAULT_FROM_EMAIL', DEFAULT_FROM_EMAIL),
    ) if not value
] if EMAIL_BACKEND.endswith('smtp.EmailBackend') else []
if RUNNING_TESTS:
    # Las pruebas nunca salen a internet, diga lo que diga el .env.
    EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
    DEFAULT_FROM_EMAIL = SERVER_EMAIL = 'FreudNote <no-reply@example.test>'
    EMAIL_MISSING_SETTINGS = []

# ---------- Producción (detrás del proxy HTTPS de Render) ----------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Las pruebas usan http://testserver: ahí la redirección rompería cada petición.
    SECURE_SSL_REDIRECT = not RUNNING_TESTS
    SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', str(365 * 24 * 60 * 60)))

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': os.environ.get('LOG_LEVEL', 'INFO')},
    # Axes registra cada intento (con correo e IP enmascarados); en pruebas solo los avisos.
    'loggers': {
        'axes': {'level': 'WARNING' if RUNNING_TESTS else 'INFO'},
        'accounts.mail': {'level': 'WARNING' if RUNNING_TESTS else 'INFO'},
        'accounts.password_reset': {'level': 'ERROR' if RUNNING_TESTS else 'INFO'},
        # WeasyPrint registra cada paso del render; solo interesan los errores.
        'weasyprint': {'level': 'ERROR'},
        'fontTools': {'level': 'ERROR'},
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'