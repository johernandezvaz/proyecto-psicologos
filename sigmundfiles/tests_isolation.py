"""Las pruebas nunca tocan servicios reales (T13): base SQLite local y archivos en disco temporal."""
from django.conf import settings
from django.core.files.storage import default_storage
from django.db import connection
from django.test import SimpleTestCase


class TestEnvironmentIsIsolatedTests(SimpleTestCase):
    def test_database_is_sqlite(self):
        # Si falla, la suite estaría creando su base en el servidor de DATABASE_URL.
        self.assertEqual(connection.vendor, 'sqlite')
        self.assertEqual(settings.DATABASES['default']['ENGINE'], 'django.db.backends.sqlite3')

    def test_cloudinary_is_never_used(self):
        self.assertFalse(settings.USE_CLOUDINARY)
        self.assertNotIn('Cloudinary', default_storage.__class__.__name__)
