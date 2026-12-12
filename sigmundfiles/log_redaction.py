"""Quita de los logs de acceso los tokens de recuperación de contraseña.

El enlace del correo es /accounts/reset/<uid>/<token>/. Django lo cambia enseguida por
.../set-password/, pero la primera petición quedaría en el log de Gunicorn (y en los de Render).
"""
import re

RESET_TOKEN = re.compile(r'(/accounts/reset/[^/\s?]+/)(?!set-password/)[^/\s?]+')
REDACTED = '[token]'


def redact(text):
    if not text:
        return text
    return RESET_TOKEN.sub(lambda m: m.group(1) + REDACTED, text)
