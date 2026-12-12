"""Archivos subidos (fotos de pacientes, imágenes de notas, nubes de palabras) en Cloudinary.

El disco de Render se borra en cada despliegue, así que los archivos subidos no pueden vivir ahí.

Son datos clínicos, así que:
- Se suben como recursos **privados** (`type='private'`): no existe una URL pública permanente.
- Cada vez que una página los muestra se genera una URL **firmada que caduca**
  (CLOUDINARY_URL_TTL, 1 hora por defecto). Solo la reciben quienes ya pasaron el filtro
  por psicólogo de la vista; una URL filtrada deja de servir al caducar.
- El nombre en Cloudinary es aleatorio: el nombre original del archivo (que podría llevar
  el nombre del paciente) nunca sale del servidor.
"""
import posixpath
import time
import urllib.request
import uuid

import cloudinary
import cloudinary.api
import cloudinary.uploader
import cloudinary.utils
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible

RESOURCE = {'resource_type': 'image', 'type': 'private'}


@deconstructible
class PrivateCloudinaryStorage(Storage):
    def __init__(self):
        cloudinary.config(
            cloud_name=settings.CLOUDINARY['cloud_name'],
            api_key=settings.CLOUDINARY['api_key'],
            api_secret=settings.CLOUDINARY['api_secret'],
            secure=True,
            # Las subidas desde el servidor van firmadas con la API secret: no usan preset.
            # El SDK leería CLOUDINARY_UPLOAD_PRESET del entorno; se anula a propósito.
            upload_preset=None,
        )
        self.folder = settings.CLOUDINARY['folder']
        self.ttl = settings.CLOUDINARY['url_ttl']

    # El nombre guardado en la BD es "<carpeta>/<uuid>.<ext>"; el public_id es sin extensión.
    @staticmethod
    def _split(name):
        public_id, ext = posixpath.splitext(name)
        return public_id, ext.lstrip('.').lower() or 'jpg'

    def generate_filename(self, filename):
        # Rutas con "/" en cualquier sistema (la versión base usa os.path y en Windows pondría "\\").
        return posixpath.normpath(filename.replace('\\', '/'))

    def get_available_name(self, name, max_length=None):
        directory = posixpath.dirname(name)  # p. ej. patient_photos
        ext = posixpath.splitext(name)[1].lower() or '.jpg'
        return posixpath.join(self.folder, directory, f'{uuid.uuid4().hex}{ext}')

    def _save(self, name, content):
        public_id, _ = self._split(name)
        content.seek(0)
        result = cloudinary.uploader.upload(
            content, public_id=public_id, overwrite=False, use_filename=False, **RESOURCE,
        )
        return f"{result['public_id']}.{result['format']}"

    def _open(self, name, mode='rb'):
        with urllib.request.urlopen(self.url(name), timeout=30) as response:  # noqa: S310 (URL propia)
            return ContentFile(response.read(), name=name)

    def delete(self, name):
        if name:
            public_id, _ = self._split(name)
            cloudinary.uploader.destroy(public_id, invalidate=True, **RESOURCE)

    def exists(self, name):
        return False  # los nombres son aleatorios: nunca chocan

    def size(self, name):
        public_id, _ = self._split(name)
        return cloudinary.api.resource(public_id, **RESOURCE)['bytes']

    def url(self, name):
        public_id, fmt = self._split(name)
        return cloudinary.utils.private_download_url(
            public_id, fmt, expires_at=int(time.time()) + self.ttl, **RESOURCE,
        )
