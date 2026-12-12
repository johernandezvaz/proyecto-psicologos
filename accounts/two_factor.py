"""Verificación en dos pasos: TOTP (django-otp) más códigos de recuperación de un solo uso.

El QR se genera aquí mismo (segno, SVG en la página): la clave secreta nunca sale a un servicio externo.
"""
import io
from base64 import b32encode

import segno
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.models import RecoveryCode


def confirmed_device(user):
    return TOTPDevice.objects.filter(user=user, confirmed=True).first()


def is_enabled(user):
    return TOTPDevice.objects.filter(user=user, confirmed=True).exists()


def pending_device(user):
    """Dispositivo sin confirmar para el enrolamiento (el mismo mientras no se confirme)."""
    device = TOTPDevice.objects.filter(user=user, confirmed=False).first()
    return device or TOTPDevice.objects.create(user=user, name='Aplicación de autenticación', confirmed=False)


def secret_for_display(device):
    """Clave en base32 en grupos de 4, para escribirla a mano si no se puede escanear."""
    secret = b32encode(device.bin_key).decode().rstrip('=')
    return ' '.join(secret[i:i + 4] for i in range(0, len(secret), 4))


def qr_svg(device):
    buffer = io.BytesIO()
    segno.make(device.config_url, error='m').save(
        buffer, kind='svg', xmldecl=False, svgns=True, scale=5, border=4,
        dark='#0F1D33', light='#FFFFFF', svgclass='two-factor-qr__code', lineclass=None,
    )
    return buffer.getvalue().decode()


def clean_code(code):
    return ''.join(ch for ch in (code or '') if ch.isalnum())


def verify(user, code):
    """'totp', 'recovery' o None. Un código de 6 dígitos se prueba como TOTP; uno largo, como de recuperación."""
    code = clean_code(code)
    if code.isdigit() and len(code) == 6:
        device = confirmed_device(user)
        return 'totp' if device and device.verify_token(code) else None
    return 'recovery' if RecoveryCode.use(user, code) else None


@transaction.atomic
def enable(device):
    """Confirma el dispositivo (tras verificar un código) y devuelve los códigos de recuperación nuevos."""
    TOTPDevice.objects.filter(user=device.user).exclude(pk=device.pk).delete()
    device.confirmed = True
    device.save(update_fields=['confirmed'])
    return RecoveryCode.generate_for(device.user)


@transaction.atomic
def disable(user):
    TOTPDevice.objects.filter(user=user).delete()
    RecoveryCode.objects.filter(user=user).delete()


def remaining_recovery_codes(user):
    return RecoveryCode.objects.filter(user=user, used_at__isnull=True).count()
