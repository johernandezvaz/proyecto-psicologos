from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords
from patients.models import Patient

class NoteQuerySet(models.QuerySet):
    def active(self):
        return self.filter(archived_at__isnull=True)

    def archived(self):
        return self.filter(archived_at__isnull=False)


class Note(models.Model):
    """Nota de sesión. No se borra: se archiva (DESIGN.md › note-item) y cada cambio queda en el historial."""
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='notes')
    session_date = models.DateField('Fecha de la sesión', default=timezone.localdate)
    duration_minutes = models.PositiveSmallIntegerField('Duración (minutos)', null=True, blank=True)
    # Puede ir vacío si la nota es solo una imagen; NoteForm exige al menos una de las dos cosas.
    content = models.TextField(verbose_name='Contenido de la nota', blank=True)
    image = models.ImageField(upload_to='notes_images/', blank=True, null=True, verbose_name='Imagen de la nota')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    history = HistoricalRecords()

    objects = NoteQuerySet.as_manager()

    class Meta:
        ordering = ['-session_date', '-created_at']

    def __str__(self):
        return f"Nota {self.pk} · {self.session_date:%d/%m/%Y}"  # sin nombre del paciente

    @property
    def is_archived(self):
        return self.archived_at is not None

    @property
    def was_edited(self):
        """True si se modificó más de un minuto después de crearse."""
        return (self.updated_at - self.created_at).total_seconds() > 60

