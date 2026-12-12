"""Dominio futuro: redirección al host canónico (apagada por defecto) y /healthz siempre en 200."""
from django.test import TestCase, override_settings

from sigmundfiles.tests_settings import load_settings

SITE = 'https://dominio-futuro.example'
HOSTS = ['dominio-futuro.example', 'sigmundfiles.onrender.com']


@override_settings(SITE_URL=SITE, ALLOWED_HOSTS=HOSTS)
class CanonicalHostRedirectTests(TestCase):
    def test_off_by_default(self):
        response = self.client.get('/accounts/login/', HTTP_HOST='sigmundfiles.onrender.com')
        self.assertEqual(response.status_code, 200)

    @override_settings(CANONICAL_HOST_REDIRECT=True)
    def test_other_host_gets_301_to_same_path_on_site_url(self):
        response = self.client.get('/accounts/login/?next=/patients/', HTTP_HOST='sigmundfiles.onrender.com')
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response['Location'], SITE + '/accounts/login/?next=/patients/')

    @override_settings(CANONICAL_HOST_REDIRECT=True)
    def test_canonical_host_is_served(self):
        response = self.client.get('/accounts/login/', HTTP_HOST='Dominio-Futuro.example')
        self.assertEqual(response.status_code, 200)

    @override_settings(CANONICAL_HOST_REDIRECT=True)
    def test_post_keeps_method_with_308(self):
        response = self.client.post('/accounts/login/', HTTP_HOST='sigmundfiles.onrender.com')
        self.assertEqual(response.status_code, 308)
        self.assertEqual(response['Location'], SITE + '/accounts/login/')

    @override_settings(CANONICAL_HOST_REDIRECT=True)
    def test_unknown_hosts_are_still_rejected(self):
        response = self.client.get('/', HTTP_HOST='atacante.example')
        self.assertEqual(response.status_code, 400)

    def test_requires_site_url(self):
        result = load_settings(BUILD_PHASE='1', CANONICAL_HOST_REDIRECT='True', SITE_URL='',
                               CHECK_EXPR='settings.CANONICAL_HOST_REDIRECT')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('SITE_URL', result.stderr)


@override_settings(SITE_URL=SITE, ALLOWED_HOSTS=HOSTS)
class HealthCheckTests(TestCase):
    def test_ok_without_database(self):
        with self.assertNumQueries(0):
            response = self.client.get('/healthz')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'ok\n')
        self.assertEqual(response['Cache-Control'], 'no-store')

    @override_settings(CANONICAL_HOST_REDIRECT=True, SECURE_SSL_REDIRECT=True)
    def test_not_redirected_and_any_host(self):
        for host in ('sigmundfiles.onrender.com', '10.0.0.5:10000', 'localhost'):
            with self.subTest(host):
                response = self.client.get('/healthz', HTTP_HOST=host)
                self.assertEqual(response.status_code, 200)

    def test_head_works_and_other_methods_fall_through(self):
        self.assertEqual(self.client.head('/healthz').status_code, 200)
        self.assertNotEqual(self.client.post('/healthz').status_code, 200)
