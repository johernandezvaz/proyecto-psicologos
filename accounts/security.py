"""Límite de intentos de inicio de sesión (django-axes) y sesión por inactividad (T11)."""
from axes.handlers.proxy import AxesProxyHandler
from django.conf import settings
from django.contrib.auth.signals import user_login_failed
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views import View

from accounts.forms.auth import LoginForm, normalize_email

LOCKOUT_MESSAGE = (
    'Hay demasiados intentos fallidos. Por seguridad, espera 15 minutos antes de volver a intentarlo.'
)


def client_ip(request):
    """IP que vio el proxy de confianza más lejano (ver TRUSTED_PROXY_COUNT en settings)."""
    hops = settings.TRUSTED_PROXY_COUNT
    if hops:
        forwarded = [ip.strip() for ip in request.META.get('HTTP_X_FORWARDED_FOR', '').split(',') if ip.strip()]
        if len(forwarded) >= hops:
            return forwarded[-hops]
    return request.META.get('REMOTE_ADDR', '')


def login_username(request, credentials=None):
    """Correo normalizado: Ana@X.com y ana@x.com cuentan como el mismo intento."""
    value = (credentials or {}).get('username') or request.POST.get('username', '')
    return normalize_email(value)


def is_locked_out(request, email):
    """¿Axes bloquea a este correo o a esta IP? (para pasos de verificación fuera del formulario de login)"""
    return AxesProxyHandler.is_locked(request, credentials={'username': email})


def record_failure(request, email):
    """Cuenta un intento fallido en Axes (código de 2 pasos, contraseña al reautenticar).
    Devuelve True si con este intento quedó bloqueado."""
    user_login_failed.send(sender=__name__, credentials={'username': email}, request=request)
    return bool(getattr(request, 'axes_locked_out', False))


def lockout_response(request, original_response=None, credentials=None):
    """Mismo mensaje exista o no la cuenta: el bloqueo no revela qué correos están registrados."""
    form = LoginForm(request, data=request.POST or None)
    form.errors.clear()  # solo el aviso de bloqueo, sin "correo o contraseña incorrectos"
    context = {
        'form': form,
        'error_list': [{'id': '', 'label': '', 'message': LOCKOUT_MESSAGE}],
        'next': request.POST.get('next', ''),
    }
    return render(request, 'accounts/login.html', context, status=429)


class SessionKeepAliveView(View):
    """"Seguir trabajando" del aviso de inactividad. Con SESSION_SAVE_EVERY_REQUEST, la petición
    misma renueva los 30 minutos."""

    def post(self, request):
        if not request.user.is_authenticated:
            return JsonResponse({'detail': 'La sesión expiró.'}, status=401)
        return HttpResponse(status=204)
