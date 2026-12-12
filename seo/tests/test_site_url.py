"""SITE_URL: URLs absolutas sin dominio escrito a mano, con respaldo en el host de la petición."""
from django.template import Context, Template
from django.test import RequestFactory, SimpleTestCase, override_settings

from seo import urls_absolute
from sigmundfiles.tests_settings import load_settings


class SiteUrlTests(SimpleTestCase):
    def setUp(self):
        urls_absolute._warned = False
        self.request = RequestFactory().get('/accounts/login/', HTTP_HOST='host-de-la-peticion.test')

    @override_settings(SITE_URL='https://dominio.example')
    def test_absolute_url_uses_site_url(self):
        self.assertEqual(urls_absolute.absolute_url('/accounts/login/', self.request),
                         'https://dominio.example/accounts/login/')
        self.assertEqual(urls_absolute.absolute_url('x/'), 'https://dominio.example/x/')
        self.assertEqual(urls_absolute.absolute_url('https://otro.example/a'), 'https://otro.example/a')

    @override_settings(SITE_URL='', DEBUG=False, ALLOWED_HOSTS=['host-de-la-peticion.test'])
    def test_missing_site_url_warns_once_and_uses_request_host(self):
        with self.assertLogs('seo.urls_absolute', 'WARNING') as logs:
            first = urls_absolute.absolute_url('/a/', self.request)
            urls_absolute.absolute_url('/b/', self.request)
        self.assertEqual(first, 'http://host-de-la-peticion.test/a/')
        self.assertEqual(len(logs.output), 1)
        self.assertIn('SITE_URL', logs.output[0])

    @override_settings(SITE_URL='https://dominio.example')
    def test_context_processor_and_template_tags(self):
        html = Template("{% load seo %}{{ site_url }}|{% absolute_url request.path %}|"
                        "{% absolute_static 'img/brand/og-image.png' %}").render(
            Context({'request': self.request, 'site_url': 'https://dominio.example'}))
        self.assertEqual(html, 'https://dominio.example|https://dominio.example/accounts/login/|'
                               'https://dominio.example/static/img/brand/og-image.png')

    def test_settings_strip_trailing_slash_and_reject_bad_scheme(self):
        ok = load_settings(BUILD_PHASE='1', SITE_URL='https://dominio.example/', CHECK_EXPR='settings.SITE_URL')
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(ok.stdout.strip(), 'https://dominio.example')
        bad = load_settings(BUILD_PHASE='1', SITE_URL='dominio.example', CHECK_EXPR='settings.SITE_URL')
        self.assertNotEqual(bad.returncode, 0)
