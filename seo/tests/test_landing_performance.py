"""Rendimiento básico de la landing: tamaño en las imágenes, lazy fuera del primer pantallazo, precarga."""
import re

from django.test import TestCase
from django.urls import reverse

IMG = re.compile(r'<img\b[^>]*>')


class LandingPerformanceTests(TestCase):
    def setUp(self):
        self.html = self.client.get(reverse('landing')).content.decode()

    def test_every_image_has_width_and_height(self):
        images = IMG.findall(self.html)
        self.assertTrue(images)
        for tag in images:
            with self.subTest(tag):
                self.assertRegex(tag, r'\swidth="\d+"')
                self.assertRegex(tag, r'\sheight="\d+"')

    def test_only_images_below_the_fold_are_lazy(self):
        header = self.html[:self.html.index('<main')]
        footer = self.html[self.html.index('<footer'):]
        self.assertNotIn('loading="lazy"', header)
        for tag in IMG.findall(footer):
            self.assertIn('loading="lazy"', tag)

    def test_hero_fonts_are_preloaded(self):
        head = self.html[:self.html.index('</head>')]
        for font in ('newsreader-latin-300', 'inter-latin-400'):
            with self.subTest(font):
                self.assertRegex(head, rf'<link rel="preload" href="[^"]*{font}[^"]*\.woff2" as="font" '
                                       r'type="font/woff2" crossorigin>')
