"""Configuración de Gunicorn (se carga sola desde el directorio de trabajo, /app en Docker).

Las opciones de arranque siguen en el CMD del Dockerfile; aquí solo se cambia el logger para
que el log de accesos nunca guarde tokens de recuperación de contraseña.
"""
from gunicorn.glogging import Logger

from sigmundfiles.log_redaction import redact


class RedactingLogger(Logger):
    def atoms(self, resp, req, environ, request_time):
        atoms = super().atoms(resp, req, environ, request_time)
        for key in ('r', 'U', 'f'):  # línea de petición, ruta y referer
            atoms[key] = redact(atoms.get(key))
        return atoms


logger_class = RedactingLogger
