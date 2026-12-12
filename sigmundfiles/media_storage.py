"""Archivos subidos (fotos de pacientes e imágenes de notas) en Cloudinary.

El disco de Render se borra en cada despliegue, así que los archivos subidos no pueden vivir ahí.

Son datos clínicos, así que:
- Se suben como recursos **privados** (`type='private'`): no existe una URL pública permanente.
- Las páginas los muestran con una URL **firmada que caduca** (CLOUDINARY_URL_TTL, 5 minutos
  por defecto). Solo la reciben quienes ya pasaron el filtro por psicólogo de la vista; una URL
  filtrada deja de servir al caducar.
- La URL firmada se reutiliza mientras le quede vida suficiente (caché en memoria por proceso):
  así la URL de una foto es la misma entre páginas y el navegador puede cachear la imagen.
- El nombre en Cloudinary es aleatorio: el nombre original del archivo (que podría llevar
  el nombre del paciente) nunca sale del servidor.
"""
import posixpath
import threading
import time
import urllib.request
import uuid

import cloudinary
import cloudinary.api
import cloudinary.exceptions
import cloudinary.uploader
import cloudinary.utils
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible

RESOURCE = {'resource_type': 'image', 'type': 'private'}
MAX_CACHED_URLS = 5000
# Cloudinary admite como máximo 100 public_ids por llamada de borrado o de listado.
BATCH = 100

# Caché compartida por todas las instancias del storage del proceso: nombre -> (url, expires_at).
_url_cache = {}
_url_cache_lock = threading.Lock()


def clear_url_cache():
    with _url_cache_lock:
        _url_cache.clear()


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
            with _url_cache_lock:
                _url_cache.pop(name, None)
            cloudinary.uploader.destroy(public_id, invalidate=True, **RESOURCE)

    def list_resources(self):
        """Recursos privados bajo la carpeta del proyecto: [{'name', 'created_at'}]."""
        resources, cursor = [], None
        while True:
            page = cloudinary.api.resources(
                prefix=f'{self.folder}/', max_results=BATCH, next_cursor=cursor, **RESOURCE,
            )
            resources += [
                {'name': f"{r['public_id']}.{r['format']}", 'created_at': r.get('created_at', '')}
                for r in page.get('resources', [])
            ]
            cursor = page.get('next_cursor')
            if not cursor:
                return resources

    def delete_folder(self, subfolder):
        """Borra todos los recursos privados bajo <carpeta>/<subfolder>/. Devuelve cuántos."""
        prefix, deleted = f'{self.folder}/{subfolder.strip("/")}/', 0
        while True:
            result = cloudinary.api.delete_resources_by_prefix(prefix, invalidate=True, **RESOURCE)
            deleted += sum(1 for status in result.get('deleted', {}).values() if status == 'deleted')
            if not result.get('partial'):  # Cloudinary borra por tandas de 1000
                break
        try:
            cloudinary.api.delete_folder(prefix.rstrip('/'))
        except cloudinary.exceptions.Error:
            pass  # la carpeta ya no existe o el plan no usa carpetas
        return deleted

    def delete_many(self, names):
        public_ids = [self._split(name)[0] for name in names]
        for start in range(0, len(public_ids), BATCH):
            cloudinary.api.delete_resources(public_ids[start:start + BATCH], invalidate=True, **RESOURCE)
        with _url_cache_lock:
            for name in names:
                _url_cache.pop(name, None)

    def exists(self, name):
        return False  # los nombres son aleatorios: nunca chocan

    def size(self, name):
        public_id, _ = self._split(name)
        return cloudinary.api.resource(public_id, **RESOURCE)['bytes']

    def url(self, name):
        """URL firmada; se reutiliza mientras le quede al menos `margin` de vida.

        El margen garantiza que una página recién servida tenga tiempo de cargar sus imágenes.
        """
        now = int(time.time())
        margin = min(60, self.ttl // 5)
        with _url_cache_lock:
            cached = _url_cache.get(name)
        if cached and cached[1] - now > margin:
            return cached[0]

        public_id, fmt = self._split(name)
        expires_at = now + self.ttl
        url = cloudinary.utils.private_download_url(public_id, fmt, expires_at=expires_at, **RESOURCE)
        with _url_cache_lock:
            if len(_url_cache) >= MAX_CACHED_URLS:
                for key in [k for k, (_, exp) in _url_cache.items() if exp - now <= margin]:
                    del _url_cache[key]
                if len(_url_cache) >= MAX_CACHED_URLS:
                    _url_cache.clear()
            _url_cache[name] = (url, expires_at)
        return url
