"""Envía un correo de prueba (sin datos clínicos) para confirmar la configuración SMTP.

    python manage.py send_test_email tu@correo.com

Muestra el servidor usado y el resultado; nunca el usuario ni la contraseña SMTP.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.utils import timezone

from accounts.mail import send_mail_template


def backend_label():
    backend = settings.EMAIL_BACKEND.rsplit('.', 2)[-2]
    if backend != 'smtp':
        return f'backend "{backend}"'
    security = 'TLS' if settings.EMAIL_USE_TLS else 'sin TLS'
    return f'SMTP {settings.EMAIL_HOST or "(sin EMAIL_HOST)"}:{settings.EMAIL_PORT or "?"} ({security})'


class Command(BaseCommand):
    help = 'Envía un correo de prueba sin datos clínicos para comprobar la configuración de correo.'

    def add_arguments(self, parser):
        parser.add_argument('email', help='Dirección que recibirá el correo de prueba.')

    def handle(self, *args, **options):
        email = options['email'].strip()
        try:
            validate_email(email)
        except ValidationError as exc:
            raise CommandError('La dirección no es válida.') from exc

        self.stdout.write(f'Enviando con {backend_label()}…')
        result = send_mail_template('test_email', email, {'sent_at': timezone.localtime()})
        if not result.ok:
            raise CommandError(f'No se pudo enviar: {result.error}')
        self.stdout.write(self.style.SUCCESS(f'Correo de prueba enviado a {email}. Revisa la bandeja (y la de spam).'))
