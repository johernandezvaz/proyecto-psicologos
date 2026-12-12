"""Verificación de buscadores: meta tags opcionales, solo en la landing."""
from django.test import TestCase, override_settings
from django.urls import reverse

GOOGLE = '<meta name="google-site-verification" content="codigo-google">'
BING = '<meta name="msvalidate.01" content="codigo-bing">'


class SiteVerificationTests(TestCase):
    @override_settings(GOOGLE_SITE_VERIFICATION='codigo-google', BING_SITE_VERIFICATION='codigo-bing')
    def test_printed_only_on_the_landing(self):
        landing = self.client.get(reverse('landing'))
        self.assertContains(landing, GOOGLE, html=False)
        self.assertContains(landing, BING, html=False)
        for name in ('login', 'register', 'password_reset'):
            with self.subTest(name):
                response = self.client.get(reverse(name))
                self.assertNotContains(response, 'google-site-verification')
                self.assertNotContains(response, 'msvalidate.01')

    @override_settings(GOOGLE_SITE_VERIFICATION='codigo-google', BING_SITE_VERIFICATION='')
    def test_only_configured_ones(self):
        landing = self.client.get(reverse('landing'))
        self.assertContains(landing, GOOGLE, html=False)
        self.assertNotContains(landing, 'msvalidate.01')

    def test_nothing_without_variables(self):
        landing = self.client.get(reverse('landing'))
        self.assertNotContains(landing, 'google-site-verification')
        self.assertNotContains(landing, 'msvalidate.01')

    @override_settings(GOOGLE_SITE_VERIFICATION='"><script>x</script>')
    def test_value_is_escaped(self):
        self.assertNotContains(self.client.get(reverse('landing')), '<script>x</script>')
