"""Qué páginas pueden indexar los buscadores. Regla única para la cabecera, la meta y el sitemap.

Se indexa por lista blanca: todo lo que no esté aquí (páginas con sesión, cambio y recuperación de
contraseña con token, verificación en dos pasos, errores, exportaciones…) sale con noindex.
"""
# Páginas públicas que aparecen en sitemap.xml y que robots.txt permite rastrear.
SITEMAP_PAGES = ('landing', 'login', 'register', 'privacy', 'terms')

# Públicas sin datos de nadie: además de las del sitemap, la de pedir el enlace de recuperación
# (tiene metadatos para compartirla, pero robots.txt no la rastrea: vive bajo /accounts/).
INDEXABLE_PAGES = frozenset({*SITEMAP_PAGES, 'password_reset'})

# Archivos para buscadores: no son páginas, no llevan noindex.
CRAWLER_FILES = frozenset({'robots_txt', 'sitemap'})

NOINDEX = 'noindex, nofollow'


def is_indexable(request, status_code=200):
    match = getattr(request, 'resolver_match', None)
    return bool(match) and match.url_name in INDEXABLE_PAGES and status_code < 400


def wants_noindex(request, status_code=200):
    match = getattr(request, 'resolver_match', None)
    if match and match.url_name in CRAWLER_FILES and status_code < 400:
        return False
    return not is_indexable(request, status_code)
