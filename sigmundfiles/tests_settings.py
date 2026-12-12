"""Arranque de settings en producción (T1): sustituye a un `docker build` cuando no hay Docker."""
import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BASE_DIR = Path(__file__).resolve().parent.parent
CHECK = 'import django; django.setup(); from django.conf import settings; print({expr})'


def load_settings(CHECK_EXPR='settings.USE_CLOUDINARY', **env):
    # Las variables vacías impiden que python-dotenv las tome del .env local (ni secretos ni correo real).
    base = {k: v for k, v in os.environ.items() if not k.startswith(('CLOUDINARY', 'BUILD_PHASE'))}
    base.update({
        'DJANGO_SETTINGS_MODULE': 'sigmundfiles.settings', 'SECRET_KEY': 'x', 'DEBUG': 'False',
        'DATABASE_URL': 'sqlite:///:memory:', 'CLOUDINARY_CLOUD_NAME': '', 'CLOUDINARY_API_KEY': '',
        'CLOUDINARY_API_SECRET': '', 'EMAIL_BACKEND': '', 'EMAIL_HOST': '', 'EMAIL_PORT': '',
        'EMAIL_USE_TLS': '', 'EMAIL_HOST_USER': '', 'EMAIL_HOST_PASSWORD': '', 'DEFAULT_FROM_EMAIL': '', 'SITE_URL': '', **env,
    })
    return subprocess.run([sys.executable, '-c', CHECK.format(expr=CHECK_EXPR)], cwd=BASE_DIR, env=base,
                          capture_output=True, text=True, timeout=120)


class ProductionSettingsTests(SimpleTestCase):
    def test_build_phase_does_not_require_cloudinary(self):
        """El paso collectstatic del Dockerfile corre con BUILD_PHASE=1 y sin secretos."""
        result = load_settings(BUILD_PHASE='1')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_runtime_requires_cloudinary(self):
        result = load_settings()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('CLOUDINARY', result.stderr)
