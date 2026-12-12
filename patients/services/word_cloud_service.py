"""Nube de palabras por paciente (T12).

Se recalcula desde cero con las notas activas del paciente cada vez que una nota se crea,
se edita, se archiva o se restaura. Así la imagen y las frecuencias siempre corresponden
a lo que hoy dice el expediente. (Antes la imagen solo reflejaba la última nota, y editar o
archivar no la actualizaba.)

Solo existe la nube por paciente: la "global" mezclaba texto de distintos psicólogos y se eliminó.
"""
import logging

from patients.models import WordCloud
from patients.services.text_analysis_service import TextAnalysisService

logger = logging.getLogger(__name__)


class WordCloudService:
    def __init__(self):
        self.text_analysis = TextAnalysisService()

    def rebuild(self, patient):
        text = '\n'.join(patient.notes.active().values_list('content', flat=True))
        frequencies = self.text_analysis.process_text(text) if text else {}
        existing = WordCloud.objects.filter(patient=patient, cloud_type='individual').first()

        if not frequencies:
            if existing:
                existing.image.delete(save=False)
                existing.delete()
            return None

        image = self.text_analysis.generate_wordcloud(frequencies)
        cloud = existing or WordCloud(patient=patient, cloud_type='individual')
        if existing and existing.image:
            existing.image.delete(save=False)  # sin archivos huérfanos en media/
        cloud.data = frequencies
        cloud.image.save(f'wordcloud_{patient.pk}.png', image, save=False)
        cloud.save()
        return cloud


def refresh_word_cloud(patient):
    """La nube es accesoria: si falla, se registra y la nota se guarda igual."""
    try:
        WordCloudService().rebuild(patient)
    except Exception:
        logger.exception('No se pudo actualizar la nube de palabras del paciente %s', patient.pk)
