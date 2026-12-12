from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from seo.indexing import SITEMAP_PAGES


class PublicPagesSitemap(Sitemap):
    """Solo páginas públicas. Dominio y protocolo salen de SITE_URL (sin django.contrib.sites)."""
    changefreq = 'monthly'

    def items(self):
        return list(SITEMAP_PAGES)

    def location(self, item):
        return reverse(item)

    def priority(self, item):
        return 1.0 if item == 'landing' else 0.5

    def get_domain(self, site=None):
        if settings.SITE_URL:
            return urlsplit(settings.SITE_URL).netloc
        return super().get_domain(site)

    def get_protocol(self, protocol=None):
        if settings.SITE_URL:
            return urlsplit(settings.SITE_URL).scheme
        return super().get_protocol(protocol)


SITEMAPS = {'public': PublicPagesSitemap}
