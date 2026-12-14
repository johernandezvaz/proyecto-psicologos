"""Diagnostica y reenvía el correo de confirmación de una cuenta, sin hilo de fondo.

    python manage.py send_verification_email tu@correo.com

Dice en qué estado está la cuenta y, si sigue pendiente, envía el enlace en ese momento y muestra
el resultado o el error de SMTP. No respeta el límite de reenvíos (es una herramienta del operador)
ni imprime el enlace ni el token. Pensado para la Shell de Render.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounts.management.commands.send_test_email import backend_label
from accounts.verification import needs_verification, send_verification_email_now


class Command(BaseCommand):
    help = 'Revisa una cuenta y le reenvía ya el correo de confirmación, mostrando el resultado.'

    def add_arguments(self, parser):
        parser.add_argument('email', help='Correo de la cuenta registrada.')

    def handle(self, *args, **options):
        user = get_user_model().objects.filter(email__iexact=options['email'].strip()).first()
        if user is None:
            raise CommandError('No hay ninguna cuenta con ese correo. ¿El registro terminó sin errores?')
        self.stdout.write(f'Cuenta encontrada: alta {user.date_joined:%Y-%m-%d %H:%M} UTC, '
                          f'activa={user.is_active}, correo confirmado={bool(user.email_verified_at)}.')
        if not needs_verification(user):
            self.stdout.write(self.style.WARNING(
                'La cuenta no está pendiente de confirmar: no se envía nada. '
                'Si está activa, ya puede iniciar sesión.'))
            return
        if not settings.SITE_URL:
            # Sin SITE_URL el enlace saldría sin dominio y no se podría abrir desde el correo.
            raise CommandError('Falta SITE_URL: no se envía, el enlace saldría sin dominio. '
                               'Corre este comando en la Shell de Render, no en tu equipo.')
        self.stdout.write(f'Enviando con {backend_label()} desde DEFAULT_FROM_EMAIL…')
        result = send_verification_email_now(user)
        if not result.ok:
            raise CommandError(f'No se pudo enviar: {result.error}')
        self.stdout.write(self.style.SUCCESS(
            'Correo de confirmación enviado. Debe aparecer en «Enviados» de la cuenta que envía.'))
