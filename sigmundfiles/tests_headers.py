"""T22: cabeceras de seguridad y CSP sin excepciones para código en línea."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from patients.tests.factories import PASSWORD, make_psychologist
from sigmundfiles.tests_settings import load_settings

BASE_DIR = Path(settings.BASE_DIR)


class SecurityHeadersTests(TestCase):
    def assert_headers(self, response):
        csp = response['Content-Security-Policy']
        for directive in ("default-src 'self'", "script-src 'self'", "style-src 'self'",
                          "frame-ancestors 'none'", "object-src 'none'", "base-uri 'none'"):
            self.assertIn(directive, csp)
        self.assertIn('https://res.cloudinary.com', re.search(r'img-src [^;]+', csp).group())
        self.assertNotIn('unsafe-inline', csp)
        self.assertNotIn('unsafe-eval', csp)
        self.assertEqual(response['X-Frame-Options'], 'DENY')
        self.assertIn('microphone=(self)', response['Permissions-Policy'])
        self.assertIn('camera=()', response['Permissions-Policy'])
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')

    def test_public_pages(self):
        for name in ('landing', 'login', 'register'):
            with self.subTest(name):
                self.assert_headers(self.client.get(reverse(name)))

    def test_authenticated_pages(self):
        user = make_psychologist()
        self.client.login(username=user.email, password=PASSWORD)
        self.assert_headers(self.client.get(reverse('dashboard')))


class OcrWorkerCSPTests(SimpleTestCase):
    """WebAssembly se permite solo en la respuesta del worker del OCR, nunca en una página ni en otro estático."""

    def csp(self, path):
        from csp.middleware import CSPMiddleware
        from django.http import HttpResponse
        from django.test import RequestFactory

        from sigmundfiles.middleware import OcrWorkerCSPMiddleware
        chain = CSPMiddleware(OcrWorkerCSPMiddleware(lambda request: HttpResponse()))
        return chain(RequestFactory().get(path))['Content-Security-Policy']

    def test_only_the_worker_allows_wasm(self):
        base = settings.STATIC_URL + 'vendor/tesseract-7.0.0/'
        self.assertIn("'wasm-unsafe-eval'", self.csp(base + 'worker.min.js'))
        for path in ('/patients/1/notes/create/', base + 'tesseract.min.js', '/patients/worker.min.js'):
            self.assertNotIn('wasm', self.csp(path))

    def test_ocr_files_exist(self):
        base = BASE_DIR / 'static' / 'vendor' / 'tesseract-7.0.0'
        for name in ('tesseract.min.js', 'worker.min.js', 'tesseract-core-simd-lstm.wasm.js',
                     'lang/spa.traineddata.gz'):
            self.assertTrue((base / name).is_file(), name)


class NoInlineCodeTests(SimpleTestCase):
    """La CSP no permite JS ni CSS en línea: ninguna plantilla puede volver a usarlos."""
    PATTERNS = {
        'script en línea': re.compile(r'<script(?![^>]*\bsrc=)[^>]*>', re.I),
        'bloque <style>': re.compile(r'<style[\s>]', re.I),
        'atributo style': re.compile(r'\sstyle\s*=', re.I),
        'manejador on*': re.compile(r'\son[a-z]+\s*=', re.I),
        'javascript: URL': re.compile(r'javascript:', re.I),
    }

    def test_templates_and_svgs_have_no_inline_code(self):
        # templates/emails/ queda fuera: los correos necesitan estilos en línea y la CSP no les aplica.
        emails = BASE_DIR / 'templates' / 'emails'
        files = [*(p for p in BASE_DIR.joinpath('templates').rglob('*.html') if emails not in p.parents),
                 *BASE_DIR.joinpath('static').rglob('*.svg')]
        self.assertTrue(files)
        for path in files:
            text = path.read_text(encoding='utf-8')
            for label, pattern in self.PATTERNS.items():
                with self.subTest(file=str(path.relative_to(BASE_DIR)), check=label):
                    self.assertIsNone(pattern.search(text))


class ProductionHttpsTests(SimpleTestCase):
    def test_https_redirect_and_one_year_hsts(self):
        result = load_settings(
            BUILD_PHASE='1', CHECK_EXPR='(settings.SECURE_SSL_REDIRECT, settings.SECURE_HSTS_SECONDS)')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), '(True, 31536000)')


class NoDataUrisTests(SimpleTestCase):
    """img-src no admite data:: los iconos del CSS van como archivos estáticos."""

    def test_css_and_js_have_no_data_uris(self):
        for path in [*BASE_DIR.joinpath('static').rglob('*.css'), *BASE_DIR.joinpath('static').rglob('*.js')]:
            if 'vendor' in path.parts:
                continue  # el OCR no pone imágenes data: en la página
            with self.subTest(file=str(path.relative_to(BASE_DIR))):
                self.assertNotIn('data:', path.read_text(encoding='utf-8'))
