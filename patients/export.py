"""Exportación del expediente a PDF, generado en el servidor con WeasyPrint.

- WeasyPrint no sale a la red: solo puede leer static/ (CSS y fuentes) y data: URIs de imagen.
  Cualquier otra URL se rechaza, así un dato capturado nunca hace que el servidor pida nada a internet.
- Opciones (las elige el psicólogo al exportar y quedan en la bitácora):
  - `include_archived`: agrega las notas archivadas, marcadas como «Archivada».
  - `include_images`: agrega la foto del paciente y las imágenes de las notas. El servidor las lee
    del storage (Cloudinary o disco) y las incrusta como data: URI; WeasyPrint nunca ve su URL.
- El PDF vive solo en memoria: no se escribe en disco ni en Cloudinary.
"""
import base64
import io
import logging
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone

from patients.constants import MEDICAL_HISTORY_QUESTIONS
from patients.models import MedicalHistory

logger = logging.getLogger(__name__)

STATIC_DIR = (Path(settings.BASE_DIR) / 'static').resolve()
STYLESHEET = STATIC_DIR / 'css' / 'pdf' / 'record.css'


class ExportError(Exception):
    """No se pudo generar el PDF (librería o fuentes faltantes, error de render)."""


IMAGE_DATA_PREFIXES = tuple(f'data:image/{kind};base64,' for kind in ('jpeg', 'png', 'webp'))
IMAGE_TYPES = {'JPEG': 'jpeg', 'PNG': 'png', 'WEBP': 'webp'}


def is_allowed_url(url):
    """Solo file:// dentro de static/ e imágenes incrustadas (data:image/jpeg|png|webp;base64).
    Sin http, https, otros data: ni rutas fuera del proyecto."""
    if url.startswith('data:'):
        return url.startswith(IMAGE_DATA_PREFIXES)
    parsed = urlparse(url)
    if parsed.scheme != 'file' or parsed.netloc not in ('', 'localhost'):
        return False
    path = Path(url2pathname(unquote(parsed.path))).resolve()
    return path.is_relative_to(STATIC_DIR)


def static_only_fetcher():
    """url_fetcher de WeasyPrint que rechaza todo lo que no sea un archivo de static/."""
    from weasyprint.urls import URLFetcher

    class StaticOnlyFetcher(URLFetcher):
        def fetch(self, url, headers=None):
            if not is_allowed_url(url):
                raise ValueError('Recurso bloqueado en la exportación a PDF.')
            return super().fetch(url, headers)

    return StaticOnlyFetcher(allowed_protocols={'file'}, allow_redirects=False)


def image_data_uri(file):
    """Lee la imagen del storage en el servidor y la devuelve como data: URI, o None si no se puede.
    Solo acepta lo que Pillow reconoce como JPEG, PNG o WebP (las subidas ya se limpiaron al guardarse)."""
    if not file or not file.name:
        return None
    try:
        from PIL import Image

        with file.storage.open(file.name, 'rb') as handle:
            data = handle.read()
        with Image.open(io.BytesIO(data)) as image:
            kind = IMAGE_TYPES.get(image.format)
        if kind is None:
            return None
        return f'data:image/{kind};base64,' + base64.b64encode(data).decode('ascii')
    except Exception as exc:  # noqa: BLE001 - el PDF sale igual, con «imagen no disponible»
        logger.warning('No se pudo incrustar una imagen en el PDF: %s', exc.__class__.__name__)
        return None


def describe_options(include_archived, include_images):
    """Texto para la bitácora: qué incluyó la exportación (sin datos clínicos)."""
    notes = 'con notas archivadas' if include_archived else 'solo notas activas'
    images = 'con imágenes' if include_images else 'sin imágenes'
    return f'PDF {notes}, {images}'


def build_context(patient, psychologist, include_archived=False, include_images=False):
    medical_history = getattr(patient, 'medical_history', None)
    labels = dict(MedicalHistory.CONDITION_CHOICES)
    answers = [
        {'text': q['text'], 'label': labels.get(getattr(medical_history, q['id'], ''), 'Sin respuesta')}
        for q in MEDICAL_HISTORY_QUESTIONS
    ] if medical_history else []
    queryset = patient.notes.all() if include_archived else patient.notes.active()
    notes = list(queryset.order_by('session_date', 'created_at'))
    for note in notes:
        note.image_uri = image_data_uri(note.image) if include_images else None
    return {
        'patient': patient,
        'psychologist': psychologist,
        'exported_at': timezone.localtime(),
        'medical_answers': answers,
        'parents': list(patient.parents.all()),
        'siblings': list(patient.siblings.all()),
        'household': list(patient.household_members.all()),
        'notes': notes,
        'include_archived': include_archived,
        'include_images': include_images,
        'photo_uri': image_data_uri(patient.photo) if include_images else None,
    }


def render_record_pdf(patient, psychologist, include_archived=False, include_images=False):
    """Bytes del PDF del expediente. Lanza ExportError si no se puede generar."""
    context = build_context(patient, psychologist, include_archived, include_images)
    html = render_to_string('patients/export/record.html', context)
    try:
        from weasyprint import CSS, HTML
        from weasyprint.text.fonts import FontConfiguration

        fetcher = static_only_fetcher()
        fonts = FontConfiguration()  # sin esto, WeasyPrint ignora los @font-face (Inter, Newsreader)
        document = HTML(string=html, base_url=STATIC_DIR.as_uri() + '/', url_fetcher=fetcher)
        stylesheet = CSS(filename=str(STYLESHEET), url_fetcher=fetcher, font_config=fonts)
        return document.write_pdf(stylesheets=[stylesheet], font_config=fonts)
    except Exception as exc:  # noqa: BLE001 - OSError si faltan Pango/HarfBuzz, o un error de render
        # Solo la clase del error: el mensaje podría incluir fragmentos del expediente.
        logger.error('No se pudo generar el PDF del expediente: %s', exc.__class__.__name__)
        raise ExportError from exc
