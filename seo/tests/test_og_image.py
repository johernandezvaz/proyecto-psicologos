"""La imagen para compartir existe, mide 1200×630 y pesa menos de 300 KB (lo que piden las redes)."""
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase
from PIL import Image

OG_IMAGE = Path(settings.BASE_DIR) / 'static' / 'img' / 'brand' / 'og-image.png'


class OgImageTests(SimpleTestCase):
    def test_size_and_weight(self):
        self.assertTrue(OG_IMAGE.exists(), 'Genera la imagen con: python scripts/build_og_image.py')
        with Image.open(OG_IMAGE) as image:
            self.assertEqual(image.format, 'PNG')
            self.assertEqual(image.size, (1200, 630))
        self.assertLess(OG_IMAGE.stat().st_size, 300 * 1024)
