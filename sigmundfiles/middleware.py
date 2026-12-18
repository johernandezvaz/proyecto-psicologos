"""Cabecera Permissions-Policy (Django no la incluye). Se configura con PERMISSIONS_POLICY en settings."""
from django.conf import settings


class PermissionsPolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.header = ', '.join(f'{feature}={allow}' for feature, allow in settings.PERMISSIONS_POLICY.items())

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault('Permissions-Policy', self.header)
        return response


class OcrWorkerCSPMiddleware:
    """Permite WebAssembly solo al worker del OCR (static/vendor/tesseract-*).

    Un worker usa la CSP de su propia respuesta, no la de la página. Así la lectura de texto
    funciona sin añadir 'wasm-unsafe-eval' a ninguna página. Va después de CSPMiddleware.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.prefix = f'{settings.STATIC_URL}vendor/tesseract-'

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith(self.prefix) and request.path.endswith('/worker.min.js'):
            response._csp_update = {'script-src': ["'wasm-unsafe-eval'"]}
        return response
