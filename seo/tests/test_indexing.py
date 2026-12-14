"""robots.txt, sitemap.xml y noindex: solo las páginas públicas se indexan; nada privado se anuncia."""
import re

from django.test import TestCase, override_settings
from django.urls import get_resolver, reverse

from patients.tests.factories import make_psychologist, make_record
from seo.indexing import INDEXABLE_PAGES, NOINDEX

SITE = 'https://dominio-futuro.example'
META_NOINDEX = '<meta name="robots" content="noindex">'


def private_route_names():
    """Todas las rutas con nombre salvo las públicas y los archivos para buscadores."""
    names = {key for key in get_resolver().reverse_dict if isinstance(key, str)}
    return sorted(names - INDEXABLE_PAGES - {'robots_txt', 'sitemap'})


def route_kwargs(name, record):
    params = get_resolver().reverse_dict.getlist(name)[0][0][0][1]
    values = {
        'pk': record['note'].pk if name.startswith('note_') and name != 'note_create' else record['patient'].pk,
        'uidb64': 'MQ', 'token': 'set-password', 'kind': 'foto', 'history_id': 1,
    }
    return {param: values[param] for param in params}


@override_settings(SITE_URL=SITE)
class RobotsTxtTests(TestCase):
    def test_allows_only_public_pages_and_points_to_sitemap(self):
        response = self.client.get('/robots.txt')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/plain; charset=utf-8')
        lines = response.content.decode().splitlines()
        allows = [line.split(': ', 1)[1] for line in lines if line.startswith('Allow:')]
        disallows = [line.split(': ', 1)[1] for line in lines if line.startswith('Disallow:')]
        self.assertEqual(allows, ['/', reverse('login') + '$', reverse('register') + '$'])
        self.assertEqual(disallows, ['/accounts/', '/patients/', '/admin/'])
        self.assertIn(f'Sitemap: {SITE}/sitemap.xml', lines)
        self.assertNotIn('X-Robots-Tag', response.headers)

    def test_disallow_comes_after_the_allow_exceptions(self):
        text = self.client.get('/robots.txt').content.decode()
        self.assertLess(text.index('Allow: /accounts/login/$'), text.index('Disallow: /accounts/'))


@override_settings(SITE_URL=SITE)
class SitemapTests(TestCase):
    def test_lists_only_public_pages_with_site_url(self):
        response = self.client.get('/sitemap.xml')
        self.assertEqual(response.status_code, 200)
        locs = re.findall(r'<loc>(.*?)</loc>', response.content.decode())
        self.assertEqual(sorted(locs), sorted(SITE + reverse(name) for name in ('landing', 'login', 'register', 'privacy', 'terms')))
        for loc in locs:
            self.assertNotIn('/patients/', loc)
            self.assertNotIn('/profile', loc)
        # Django marca el propio XML con noindex (el archivo no sale en resultados; sus URLs sí se leen).
        self.assertEqual(response.headers['X-Robots-Tag'], 'noindex, noodp, noarchive')


@override_settings(SITE_URL=SITE)
class NoIndexTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_psychologist()
        cls.record = make_record(cls.user, first_name='Zoraida')

    def assert_noindex(self, response, label):
        self.assertEqual(response.headers.get('X-Robots-Tag'), NOINDEX, label)
        if response.status_code == 200 and response['Content-Type'].startswith('text/html'):
            self.assertContains(response, META_NOINDEX, msg_prefix=label)

    def test_every_private_route_sends_noindex_logged_in(self):
        self.client.force_login(self.user)
        names = private_route_names()
        self.assertIn('patient_detail', names)
        self.assertIn('password_change', names)
        for name in names:
            with self.subTest(name):
                url = reverse(name, kwargs=route_kwargs(name, self.record))
                self.assert_noindex(self.client.get(url), name)

    def test_every_private_route_sends_noindex_anonymous(self):
        for name in private_route_names():
            with self.subTest(name):
                url = reverse(name, kwargs=route_kwargs(name, self.record))
                self.assert_noindex(self.client.get(url), name)

    def test_password_reset_token_pages_are_noindex(self):
        response = self.client.get(reverse('password_reset_confirm', args=['MQ', 'token']), follow=True)
        self.assert_noindex(response, 'password_reset_confirm')

    def test_error_pages_are_noindex(self):
        response = self.client.get('/no-existe/')
        self.assertEqual(response.status_code, 404)
        self.assert_noindex(response, '404')
        self.assertContains(response, 'name="robots" content="noindex"', status_code=404)

    def test_public_pages_are_indexable(self):
        for name in INDEXABLE_PAGES:
            with self.subTest(name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertNotIn('X-Robots-Tag', response.headers)
                self.assertNotContains(response, 'name="robots"')

    def test_indexable_pages_never_show_patient_data(self):
        self.client.force_login(self.user)
        for name in INDEXABLE_PAGES:
            with self.subTest(name):
                response = self.client.get(reverse(name), follow=True)
                html = response.content.decode()
                if not response.headers.get('X-Robots-Tag'):
                    self.assertNotIn('Zoraida', html)
                    self.assertNotIn('Nota confidencial', html)
