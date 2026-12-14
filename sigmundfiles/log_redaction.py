"""Quita de los logs de acceso los tokens de los enlaces que llegan por correo.

- Recuperación: /accounts/reset/<uid>/<token>/. Django lo cambia enseguida por .../set-password/,
  pero la primera petición quedaría en el log de Gunicorn (y en los de Render).
- Verificación del correo: /accounts/verify/<uid>/<token>/ (sent/ y resend/ no llevan token).
"""
import re

RESET_TOKEN = re.compile(r'(/accounts/reset/[^/\s?]+/)(?!set-password/)[^/\s?]+')
VERIFY_TOKEN = re.compile(r'(/accounts/verify/(?!sent/|resend/)[^/\s?]+/)[^/\s?]+')
REDACTED = '[token]'


def redact(text):
    if not text:
        return text
    text = RESET_TOKEN.sub(lambda m: m.group(1) + REDACTED, text)
    return VERIFY_TOKEN.sub(lambda m: m.group(1) + REDACTED, text)
