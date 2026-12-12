"""URLs absolutas a partir de SITE_URL (nunca un dominio escrito a mano).

SITE_URL es la URL pública sin barra final (hoy https://sigmundfiles.onrender.com; mañana el dominio
propio). Si falta, se usa el host de la petición y, con DEBUG=False, se avisa una vez en el log.
"""
import logging

from django.conf import settings

logger = logging.getLogger(__name__)
_warned = False


def site_url(request=None):
    """URL base sin barra final."""
    global _warned
    if settings.SITE_URL:
        return settings.SITE_URL
    if not settings.DEBUG and not _warned:
        logger.warning('Falta SITE_URL: canonical, og:url y sitemap usan el host de la petición. '
                       'Configúrala en Render (ver .env.example).')
        _warned = True
    if request is not None:
        return request.build_absolute_uri('/').rstrip('/')
    return ''


def absolute_url(path, request=None):
    """'/ruta/' -> 'https://dominio/ruta/'. Las URLs que ya son absolutas se devuelven igual."""
    if path.startswith(('http://', 'https://')):
        return path
    if not path.startswith('/'):
        path = '/' + path
    return site_url(request) + path
