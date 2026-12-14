"""Verificación del correo al registrarse.

- La cuenta nace con is_active=False: ningún backend la deja entrar hasta confirmar el correo.
- El enlace /accounts/verify/<uid>/<token>/ es de un solo uso (el token incluye is_active y
  email_verified_at, que cambian al confirmar) y caduca en EMAIL_VERIFICATION_TIMEOUT (24 h).
- Los envíos (registro y «Reenviar enlace») se limitan por correo y por IP (VerificationEmailRequest).
- El correo no lleva datos clínicos y el token no queda en el log de accesos (sigmundfiles/log_redaction.py).
"""
from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.encoding import force_bytes
from django.utils.http import base36_to_int, urlsafe_base64_encode

from accounts.mail import send_mail_template, send_mail_template_later


class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    key_salt = 'accounts.verification.EmailVerificationTokenGenerator'

    def _make_hash_value(self, user, timestamp):
        verified = '' if user.email_verified_at is None else user.email_verified_at.replace(microsecond=0)
        return f'{user.pk}{user.email}{user.is_active}{verified}{timestamp}'

    def check_token(self, user, token):
        """Como el de Django, pero con su propia caducidad (EMAIL_VERIFICATION_TIMEOUT)."""
        if not (user and token):
            return False
        try:
            ts_b36, _ = token.split('-')
            ts = base36_to_int(ts_b36)
        except ValueError:
            return False
        valid = any(
            constant_time_compare(self._make_token_with_timestamp(user, ts, secret), token)
            for secret in [self.secret, *self.secret_fallbacks]
        )
        if not valid:
            return False
        return (self._num_seconds(self._now()) - ts) <= settings.EMAIL_VERIFICATION_TIMEOUT


token_generator = EmailVerificationTokenGenerator()


def needs_verification(user):
    return user is not None and not user.is_active and user.email_verified_at is None


def verification_context(user, request=None):
    """Contexto del correo. Sin petición (comando de consola), el enlace sale de SITE_URL."""
    from seo.urls_absolute import absolute_url

    path = reverse('verify_email', kwargs={
        'uidb64': urlsafe_base64_encode(force_bytes(user.pk)),
        'token': token_generator.make_token(user),
    })
    return {
        'first_name': user.first_name,
        'verify_url': request.build_absolute_uri(path) if request is not None else absolute_url(path),
        'valid_hours': settings.EMAIL_VERIFICATION_TIMEOUT // 3600,
    }


def send_verification_email(request, user):
    send_mail_template_later('verify_email', user.email, verification_context(user, request))


def send_verification_email_now(user):
    """Envío síncrono (sin hilo): devuelve MailResult con el error exacto si falla."""
    return send_mail_template('verify_email', user.email, verification_context(user))


def activate(user):
    user.is_active = True
    user.email_verified_at = timezone.now()
    user.save(update_fields=['is_active', 'email_verified_at', 'updated_at'])
