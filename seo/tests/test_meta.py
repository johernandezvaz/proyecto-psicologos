"""Metadatos de las páginas públicas: title, description, canonical, Open Graph y Twitter."""
from html.parser import HTMLParser

from django.test import TestCase, override_settings
from django.urls import reverse

SITE = 'https://dominio-futuro.example'
PUBLIC = ['landing', 'login', 'register', 'password_reset']


class HeadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.links, self.title, self.lang, self._in_title = {}, {}, '', None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'html':
            self.lang = a.get('lang')
        elif tag == 'meta' and ('property' in a or 'name' in a):
            self.meta[a.get('property') or a.get('name')] = a.get('content')
        elif tag == 'link' and a.get('rel') == 'canonical':
            self.links['canonical'] = a.get('href')
        elif tag == 'title':
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == 'title':
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def parse(response):
    parser = HeadParser()
    parser.feed(response.content.decode())
    return parser


@override_settings(SITE_URL=SITE)
class PublicMetaTests(TestCase):
    def head(self, name, **query):
        response = self.client.get(reverse(name), query)
        self.assertEqual(response.status_code, 200)
        return parse(response)

    def test_titles_and_descriptions_unique_and_within_limits(self):
        titles, descriptions = set(), set()
        for name in PUBLIC:
            with self.subTest(name):
                head = self.head(name)
                self.assertEqual(head.lang, 'es-MX')
                self.assertTrue(0 < len(head.title) <= 60, head.title)
                description = head.meta['description']
                self.assertTrue(0 < len(description) <= 155, description)
                titles.add(head.title)
                descriptions.add(description)
        self.assertEqual(len(titles), len(PUBLIC))
        self.assertEqual(len(descriptions), len(PUBLIC))

    def test_canonical_and_og_url_use_site_url_without_query(self):
        for name in PUBLIC:
            with self.subTest(name):
                head = self.head(name, next='/patients/', utm_source='x')
                expected = SITE + reverse(name)
                self.assertEqual(head.links['canonical'], expected)
                self.assertEqual(head.meta['og:url'], expected)

    def test_open_graph_and_twitter_tags(self):
        for name in PUBLIC:
            with self.subTest(name):
                meta = self.head(name).meta
                self.assertEqual(meta['og:type'], 'website')
                self.assertEqual(meta['og:site_name'], 'SigmundFiles')
                self.assertEqual(meta['og:locale'], 'es_MX')
                self.assertEqual(meta['og:image'], SITE + '/static/img/brand/og-image.png')
                self.assertEqual((meta['og:image:width'], meta['og:image:height']), ('1200', '630'))
                self.assertTrue(meta['og:image:alt'])
                self.assertTrue(meta['og:title'] and meta['og:description'])
                self.assertEqual(meta['twitter:card'], 'summary_large_image')
                self.assertEqual(meta['twitter:title'], meta['og:title'])
                self.assertEqual(meta['twitter:description'], meta['og:description'])
                self.assertEqual(meta['twitter:image'], meta['og:image'])

    def test_landing_uses_its_real_headline(self):
        response = self.client.get(reverse('landing'))
        meta = parse(response).meta
        self.assertEqual(meta['og:title'], 'El expediente de tus pacientes, en orden y a salvo.')
        self.assertContains(response, 'El expediente de tus pacientes, en orden y a salvo.</h1>', html=False)

    def test_pages_with_tokens_publish_no_canonical(self):
        response = self.client.get(reverse('password_reset_confirm', args=['MQ', 'token-secreto']), follow=True)
        head = parse(response)
        self.assertNotIn('canonical', head.links)
        self.assertNotIn('og:url', head.meta)
        self.assertNotIn('token-secreto', response.content.decode())

    @override_settings(SITE_URL='')
    def test_without_site_url_falls_back_to_request_host(self):
        head = parse(self.client.get(reverse('login')))
        self.assertEqual(head.links['canonical'], 'http://testserver' + reverse('login'))
        self.assertEqual(head.meta['og:image'], 'http://testserver/static/img/brand/og-image.png')
