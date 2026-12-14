from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponse, HttpResponsePermanentRedirect

from seo.indexing import NOINDEX, wants_noindex


class NoIndexMiddleware:
    """X-Robots-Tag: noindex, nofollow en toda respuesta que no sea una página pública indexable.

    Va después de WhiteNoise: los estáticos (CSS, fuentes, og-image.png) no pasan por aquí.
    Cubre también redirecciones al login, errores 4xx/5xx y rechazos de CSRF o de axes.
    La meta equivalente la pone el layout con la variable robots_noindex (seo.context_processors).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if wants_noindex(request, response.status_code):
            response.headers['X-Robots-Tag'] = NOINDEX
        return response


class HealthCheckMiddleware:
    """GET/HEAD /healthz → 200 "ok", antes que todo lo demás.

    Para el health check de Render: no toca la base de datos ni la sesión, y no pasa por la validación
    de host, la redirección a HTTPS ni la de dominio canónico (que la convertirían en 301/400 y Render
    podría marcar el servicio como caído). Va primero en MIDDLEWARE.
    """
    PATH = '/healthz'

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path in (self.PATH, self.PATH + '/') and request.method in ('GET', 'HEAD'):
            response = HttpResponse('ok\n', content_type='text/plain; charset=utf-8')
            response['Cache-Control'] = 'no-store'
            response['X-Robots-Tag'] = NOINDEX
            return response
        return self.get_response(request)


class CanonicalHostMiddleware:
    """Con CANONICAL_HOST_REDIRECT=True, todo host distinto del de SITE_URL redirige a SITE_URL.

    Dominio propio: sigmundfiles.com/ruta?x y sigmundfiles.onrender.com/ruta?x → https://www.sigmundfiles.com/ruta?x.
    301 en GET/HEAD; 308 en el resto para que el navegador no convierta un POST en GET.
    Apagado por defecto. El host se valida antes (get_host respeta ALLOWED_HOSTS).
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.enabled = settings.CANONICAL_HOST_REDIRECT and bool(settings.SITE_URL)
        self.canonical_host = urlsplit(settings.SITE_URL).netloc.lower() if self.enabled else ''

    def __call__(self, request):
        if self.enabled and request.get_host().lower() != self.canonical_host:
            target = settings.SITE_URL + request.get_full_path()
            if request.method in ('GET', 'HEAD'):
                return HttpResponsePermanentRedirect(target)
            response = HttpResponsePermanentRedirect(target)
            response.status_code = 308
            return response
        return self.get_response(request)
