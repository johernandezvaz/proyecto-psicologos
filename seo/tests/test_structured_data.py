"""JSON-LD de la landing: JSON válido, URLs de SITE_URL, nada inventado y permitido por la CSP."""
import json
import re

from django.test import TestCase, override_settings
from django.urls import reverse

SITE = 'https://dominio-futuro.example'
LD_JSON = re.compile(r'<script type="application/ld\+json"(?: nonce="([^"]+)")?>(.*?)</script>', re.S)


@override_settings(SITE_URL=SITE)
class StructuredDataTests(TestCase):
    def get_landing(self):
        response = self.client.get(reverse('landing'))
        blocks = LD_JSON.findall(response.content.decode())
        self.assertEqual(len(blocks), 1)
        return response, blocks[0]

    def test_is_valid_json_with_application_and_organization(self):
        _, (_, raw) = self.get_landing()
        graph = {node['@type']: node for node in json.loads(raw)['@graph']}
        app, org = graph['SoftwareApplication'], graph['Organization']
        self.assertEqual(app['name'], 'SigmundFiles')
        self.assertEqual(app['applicationCategory'], 'HealthApplication')
        self.assertEqual(app['operatingSystem'], 'Web')
        self.assertEqual(app['inLanguage'], 'es-MX')
        self.assertEqual(app['url'], SITE + '/')
        self.assertTrue(app['description'])
        self.assertEqual(org['name'], 'SigmundFiles')
        self.assertEqual(org['url'], SITE + '/')
        self.assertEqual(org['logo'], SITE + '/static/img/brand/logo-512.png')

    def test_declares_no_prices_offers_or_ratings(self):
        _, (_, raw) = self.get_landing()
        for key in ('offers', 'price', 'aggregateRating', 'review', 'priceCurrency'):
            self.assertNotIn(f'"{key}"', raw)

    def test_passes_the_csp_with_the_request_nonce(self):
        response, (nonce, _) = self.get_landing()
        self.assertTrue(nonce)
        policy = response.headers['Content-Security-Policy']
        script_src = next(d for d in policy.split(';') if d.strip().startswith('script-src')).split()
        self.assertIn(f"'nonce-{nonce}'", script_src)
        self.assertNotIn("'unsafe-inline'", policy)

    def test_nonce_changes_per_request(self):
        _, (first, _) = self.get_landing()
        _, (second, _) = self.get_landing()
        self.assertNotEqual(first, second)

    def test_other_pages_have_no_inline_script_or_nonce(self):
        response = self.client.get(reverse('login'))
        self.assertNotIn('application/ld+json', response.content.decode())
        self.assertNotIn("'nonce-", response.headers['Content-Security-Policy'])

    def test_data_cannot_break_out_of_the_script(self):
        from django.template import Context, Template
        from django.test import RequestFactory

        from seo import structured_data
        request = RequestFactory().get('/')
        original = structured_data.DESCRIPTION
        structured_data.DESCRIPTION = '</script><script>alert(1)</script>'
        try:
            html = Template('{% load seo %}{% landing_json_ld %}').render(Context({'request': request}))
        finally:
            structured_data.DESCRIPTION = original
        self.assertEqual(html.count('</script>'), 1)
        self.assertIn('\\u003C/script\\u003E', html)
