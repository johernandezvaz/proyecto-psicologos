"""Envío de correos de la app (recuperación de contraseña, avisos de seguridad, prueba).

Reglas:
- Nunca llevan datos clínicos.
- El remitente es siempre DEFAULT_FROM_EMAIL.
- Un fallo nunca tumba la petición: se registra y se devuelve MailResult(ok=False).
- El log solo dice qué tipo de correo falló y por qué (clase de error y código SMTP). Nunca el
  destinatario, el asunto, el cuerpo, los tokens ni los enlaces.
"""
import logging
import threading
from dataclasses import dataclass

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


@dataclass
class MailResult:
    ok: bool
    error: str = ''


def describe_error(exc):
    """Clase del error, código SMTP y respuesta del servidor, sin credenciales aunque el servidor las repita."""
    detail = getattr(exc, 'smtp_error', None)
    if isinstance(detail, bytes):
        detail = detail.decode('utf-8', 'replace')
    if detail is None:
        detail = str(exc)
    for secret in (settings.EMAIL_HOST_PASSWORD, settings.EMAIL_HOST_USER):
        if secret:
            detail = detail.replace(secret, '***')
    detail = ' '.join(detail.split())[:200]
    code = getattr(exc, 'smtp_code', None)
    text = exc.__class__.__name__ + (f' {code}' if code else '')
    return f'{text}: {detail}' if detail else text


def send_mail_template(kind, to, context=None):
    """Envía templates/emails/<kind>_subject.txt, <kind>.txt y <kind>.html a una dirección."""
    if settings.EMAIL_MISSING_SETTINGS:
        logger.error('Correo "%s" no enviado: faltan variables de entorno %s.',
                     kind, ', '.join(settings.EMAIL_MISSING_SETTINGS))
        return MailResult(False, 'Faltan variables: ' + ', '.join(settings.EMAIL_MISSING_SETTINGS))

    try:
        context = {'brand': 'SigmundFiles', **(context or {})}
        subject = ' '.join(render_to_string(f'emails/{kind}_subject.txt', context).split())
        message = EmailMultiAlternatives(
            subject=subject,
            body=render_to_string(f'emails/{kind}.txt', context),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[to],
        )
        message.attach_alternative(render_to_string(f'emails/{kind}.html', context), 'text/html')
        message.send(fail_silently=False)
    except Exception as exc:  # noqa: BLE001 - SMTP, red, TLS, plantilla: nunca debe tumbar la vista
        error = describe_error(exc)
        logger.error('Correo "%s" no enviado: %s', kind, error)
        return MailResult(False, error)
    logger.info('Correo "%s" enviado.', kind)
    return MailResult(True)


def send_mail_template_later(kind, to, context=None):
    """Como send_mail_template, pero sin esperar al servidor SMTP (ver EMAIL_ASYNC)."""
    if not settings.EMAIL_ASYNC:
        send_mail_template(kind, to, context)
        return
    threading.Thread(target=send_mail_template, args=(kind, to, context), daemon=True).start()
