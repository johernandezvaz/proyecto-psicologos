from seo.indexing import wants_noindex
from seo.urls_absolute import site_url


def site(request):
    """`site_url` (sin barra final) y `robots_noindex` (misma regla que la cabecera X-Robots-Tag)."""
    return {'site_url': site_url(request), 'robots_noindex': wants_noindex(request)}
