"""Exportación del expediente a PDF, generado en el servidor con WeasyPrint.

- Sin servicios externos: el único recurso que WeasyPrint puede leer es static/ (CSS y fuentes).
  Cualquier otra URL se rechaza, así un dato capturado nunca hace que el servidor pida nada a internet.
- El PDF vive solo en memoria: no se escribe en disco ni en Cloudinary.
- Sin fotos ni imágenes de notas (están en Cloudinary y no hacen falta para el expediente).
"""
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


def is_allowed_url(url):
    """Solo file:// dentro de static/ (sin http, https, data: ni rutas fuera del proyecto)."""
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


def build_context(patient, psychologist):
    medical_history = getattr(patient, 'medical_history', None)
    labels = dict(MedicalHistory.CONDITION_CHOICES)
    answers = [
        {'text': q['text'], 'label': labels.get(getattr(medical_history, q['id'], ''), 'Sin respuesta')}
        for q in MEDICAL_HISTORY_QUESTIONS
    ] if medical_history else []
    return {
        'patient': patient,
        'psychologist': psychologist,
        'exported_at': timezone.localtime(),
        'medical_answers': answers,
        'parents': list(patient.parents.all()),
        'siblings': list(patient.siblings.all()),
        'household': list(patient.household_members.all()),
        'notes': list(patient.notes.active().order_by('session_date', 'created_at')),
    }


def render_record_pdf(patient, psychologist):
    """Bytes del PDF del expediente. Lanza ExportError si no se puede generar."""
    html = render_to_string('patients/export/record.html', build_context(patient, psychologist))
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
