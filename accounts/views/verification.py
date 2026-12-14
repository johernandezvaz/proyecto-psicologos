"""Confirmación del correo al registrarse y «Reenviar enlace» (ver accounts/verification.py).

- La página de «Revisa tu correo» es la misma exista o no la cuenta, esté o no confirmada, y aunque
  ese correo haya agotado sus envíos. Pasado el límite por IP se responde 429 con un aviso genérico.
"""
import logging

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import redirect, render
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views import View
from django.views.generic import FormView, TemplateView

from accounts.forms.auth import ResendVerificationForm
from accounts.models import VerificationEmailRequest
from accounts.security import client_ip
from accounts.verification import activate, needs_verification, send_verification_email, token_generator
from accounts.views.auth import ErrorSummaryMixin

# Nunca el correo, la IP ni el enlace.
logger = logging.getLogger('accounts.verification')


def request_verification_email(request, email, user=None):
    """Anota el envío y manda el enlace si procede. Devuelve False si la IP pasó su límite."""
    ip = client_ip(request)
    if VerificationEmailRequest.ip_over_limit(ip):
        logger.warning('Verificación de correo: no se envía, límite por IP alcanzado.')
        return False
    if not VerificationEmailRequest.register(email, ip):
        logger.warning('Verificación de correo: no se envía, límite por correo alcanzado.')
        return True
    if user is None:
        user = get_user_model().objects.filter(email__iexact=email).first()
    if needs_verification(user):
        send_verification_email(request, user)
        logger.info('Verificación de correo: enviando enlace.')
    else:
        logger.info('Verificación de correo: no se envía, no hay una cuenta pendiente con ese correo.')
    return True


class VerificationSentView(TemplateView):
    template_name = 'accounts/verify_email_sent.html'


class ResendVerificationView(ErrorSummaryMixin, FormView):
    form_class = ResendVerificationForm
    template_name = 'accounts/verify_email_resend.html'

    def form_valid(self, form):
        if not request_verification_email(self.request, form.cleaned_data['email']):
            return render(self.request, 'accounts/verify_email_limited.html', status=429)
        return redirect('verify_email_sent')


class VerifyEmailView(View):
    """Abre el enlace del correo: activa la cuenta y lleva al inicio de sesión."""

    def get(self, request, uidb64, token):
        user = self.get_user(uidb64)
        if needs_verification(user) and token_generator.check_token(user, token):
            activate(user)
            messages.success(request, 'Correo confirmado. Ya puedes iniciar sesión.')
            return redirect('login')
        if user is not None and user.is_active and user.email_verified_at:
            messages.info(request, 'Tu correo ya estaba confirmado. Inicia sesión.')
            return redirect('login')
        return render(request, 'accounts/verify_email_invalid.html', status=400)

    @staticmethod
    def get_user(uidb64):
        try:
            pk = force_str(urlsafe_base64_decode(uidb64))
            return get_user_model().objects.get(pk=pk)
        except (TypeError, ValueError, OverflowError, get_user_model().DoesNotExist):
            return None
