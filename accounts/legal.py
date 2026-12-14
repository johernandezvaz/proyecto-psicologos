"""Aviso de privacidad y términos: versión vigente y aceptación.

- Al registrarse, la casilla «Acepto el aviso de privacidad y los términos» es obligatoria. Se guarda
  la versión aceptada, la fecha y la IP (LegalAcceptance).
- Si LEGAL_VERSION cambia, cualquier sesión con una aceptación anterior se manda a aceptar la nueva
  antes de seguir (accounts.middleware.LegalAcceptanceMiddleware).
- Para publicar una versión nueva: cambia el texto en templates/legal/ y sube LEGAL_VERSION.
"""
LEGAL_VERSION = '2026-12-14-borrador'
SESSION_KEY = 'legal_version_accepted'


def has_accepted_current(request):
    """¿El usuario en sesión aceptó la versión vigente? Se recuerda en la sesión para no consultar siempre."""
    if request.session.get(SESSION_KEY) == LEGAL_VERSION:
        return True
    from accounts.models import LegalAcceptance

    if LegalAcceptance.objects.filter(user=request.user, version=LEGAL_VERSION).exists():
        request.session[SESSION_KEY] = LEGAL_VERSION
        return True
    return False


def record_acceptance(request, user):
    from accounts.models import LegalAcceptance
    from accounts.security import client_ip

    LegalAcceptance.objects.create(user=user, version=LEGAL_VERSION, ip_address=client_ip(request) or None)
    if getattr(request, 'user', None) is not None and request.user.is_authenticated and request.user == user:
        request.session[SESSION_KEY] = LEGAL_VERSION
