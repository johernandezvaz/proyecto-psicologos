"""Dominio propio (sigmundfiles.com): redirección al host canónico y /healthz siempre en 200."""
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


REAL_SITE = 'https://sigmundfiles.com'
REAL_HOSTS = ['sigmundfiles.com', 'www.sigmundfiles.com', 'sigmundfiles.onrender.com']


@override_settings(SITE_URL=REAL_SITE, ALLOWED_HOSTS=REAL_HOSTS, CANONICAL_HOST_REDIRECT=True)
class RealDomainTests(TestCase):
    """sigmundfiles.com es el canónico (como en Render). www lo redirige Render en su borde, pero si una
    petición llegara a la app con www o con el host de Render, también se redirige: nunca hay bucle."""

    def test_www_is_served_and_others_redirect_to_it(self):
        self.assertEqual(self.client.get('/', HTTP_HOST='sigmundfiles.com').status_code, 200)
        for host in ('www.sigmundfiles.com', 'sigmundfiles.onrender.com'):
            with self.subTest(host):
                response = self.client.get('/privacidad/?x=1', HTTP_HOST=host)
                self.assertEqual(response.status_code, 301)
                self.assertEqual(response['Location'], REAL_SITE + '/privacidad/?x=1')

    def test_seo_urls_use_the_domain(self):
        landing = self.client.get('/', HTTP_HOST='sigmundfiles.com')
        self.assertContains(landing, f'<link rel="canonical" href="{REAL_SITE}/">', html=True)
        robots = self.client.get('/robots.txt', HTTP_HOST='sigmundfiles.com').content.decode()
        self.assertIn(f'Sitemap: {REAL_SITE}/sitemap.xml', robots)
        sitemap = self.client.get('/sitemap.xml', HTTP_HOST='sigmundfiles.com').content.decode()
        self.assertIn(f'<loc>{REAL_SITE}/privacidad/</loc>', sitemap)


class RenderBlueprintDomainTests(TestCase):
    """render.yaml: SITE_URL, ALLOWED_HOSTS y CSRF_TRUSTED_ORIGINS no se contradicen."""

    def env_values(self):
        import re
        from pathlib import Path

        from django.conf import settings
        text = (Path(settings.BASE_DIR) / 'render.yaml').read_text(encoding='utf-8')
        return dict(re.findall(r'- key: (\w+)\n\s+value: "?([^"\n]+)"?', text))

    def test_domain_is_consistent(self):
        values = self.env_values()
        self.assertEqual(values['SITE_URL'], REAL_SITE)
        hosts = values['ALLOWED_HOSTS'].split(',')
        self.assertEqual(hosts, ['sigmundfiles.com', 'www.sigmundfiles.com'])
        self.assertEqual(values['CSRF_TRUSTED_ORIGINS'].split(','), [f'https://{h}' for h in hosts])
        self.assertIn(values['CANONICAL_HOST_REDIRECT'], ('True', 'False'))


class SiteUrlHostTests(TestCase):
    """Producción del 2026-12-14: Render no tenía ALLOWED_HOSTS ni SITE_URL y el dominio daba 500."""

    def test_site_url_host_is_allowed_without_allowed_hosts(self):
        result = load_settings(BUILD_PHASE='1', SITE_URL='https://sigmundfiles.com', ALLOWED_HOSTS='',
                               CSRF_TRUSTED_ORIGINS='', RENDER_EXTERNAL_HOSTNAME='sigmundfiles.onrender.com',
                               CHECK_EXPR='(settings.ALLOWED_HOSTS, settings.CSRF_TRUSTED_ORIGINS)')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("['sigmundfiles.com', 'sigmundfiles.onrender.com']", result.stdout)
        self.assertIn("['https://sigmundfiles.com', 'https://sigmundfiles.onrender.com']", result.stdout)

    def test_hosts_are_not_duplicated(self):
        result = load_settings(BUILD_PHASE='1', SITE_URL='https://sigmundfiles.com',
                               ALLOWED_HOSTS='sigmundfiles.com,www.sigmundfiles.com',
                               CSRF_TRUSTED_ORIGINS='https://sigmundfiles.com',
                               CHECK_EXPR='(settings.ALLOWED_HOSTS, settings.CSRF_TRUSTED_ORIGINS)')
        self.assertIn("(['sigmundfiles.com', 'www.sigmundfiles.com'], ['https://sigmundfiles.com'])", result.stdout)

    @override_settings(SITE_URL='', ALLOWED_HOSTS=['sigmundfiles.onrender.com'], DEBUG=False)
    def test_disallowed_host_is_a_400_not_a_500(self):
        response = self.client.get('/', HTTP_HOST='sigmundfiles.com')
        self.assertEqual(response.status_code, 400)
