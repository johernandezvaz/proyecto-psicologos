"""Condiciones que una sesión debe cumplir antes de usar la app.

1. LegalAcceptanceMiddleware: haber aceptado la versión vigente del aviso de privacidad y los
   términos (accounts/legal.py). Si no, solo puede aceptarla, leerla o salir.
2. RequireTwoFactorMiddleware: con REQUIRE_2FA=True, tener la verificación en dos pasos activa. Si no,
   solo puede abrir el enrolamiento, cerrar sesión, mantener viva la sesión y las páginas públicas.
   Con False (por defecto) no hace nada.
"""
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse

PUBLIC_PAGES = frozenset({'landing', 'privacy', 'terms', 'robots_txt', 'sitemap'})
SESSION_PAGES = frozenset({'logout', 'session_keepalive'})

# Rutas que siguen abiertas mientras falta la 2FA. Las páginas públicas no muestran datos de nadie.
ALLOWED_WITHOUT_2FA = PUBLIC_PAGES | SESSION_PAGES | {'two_factor_setup', 'legal_accept'}
ALLOWED_WITHOUT_LEGAL = PUBLIC_PAGES | SESSION_PAGES | {'legal_accept'}


class LegalAcceptanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not request.user.is_authenticated:
            return None
        match = request.resolver_match
        if match is not None and match.url_name in ALLOWED_WITHOUT_LEGAL:
            return None
        from accounts.legal import has_accepted_current

        if has_accepted_current(request):
            return None
        url = reverse('legal_accept')
        if request.method == 'GET':
            url += '?' + urlencode({'next': request.get_full_path()})
        return redirect(url)


class RequireTwoFactorMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not settings.REQUIRE_2FA or not request.user.is_authenticated:
            return None
        match = request.resolver_match
        if match is not None and match.url_name in ALLOWED_WITHOUT_2FA:
            return None
        from accounts import two_factor

        if two_factor.is_enabled(request.user):
            return None
        messages.info(request, 'Para usar SigmundFiles, primero activa la verificación en dos pasos.')
        return redirect('two_factor_setup')
