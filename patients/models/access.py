from datetime import timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import models
from django.utils import timezone

from patients.models.patient import Patient


class AppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionDenied('La bitácora de accesos no se puede modificar.')

    def delete(self):
        raise PermissionDenied('La bitácora de accesos no se puede borrar.')


class AccessLog(models.Model):
    """Bitácora append-only: toda lectura de datos clínicos (ver docs/BITACORA.md).

    - Solo se agregan filas: modificar o borrar lanza PermissionDenied y, en PostgreSQL, un trigger
      (migración 0007) rechaza UPDATE, DELETE y TRUNCATE aunque se use SQL directo.
    - Las FK no tienen restricción en la base: la bitácora sobrevive aunque se borre un usuario o paciente.
    - Sin borrado ni retención automática: el expediente se conserva al menos 5 años (NOM-004).
    - Las lecturas repetidas (mismo usuario, paciente, acción y nota) en menos de DEDUPE_WINDOW
      no se vuelven a registrar. Las exportaciones se registran siempre.
    """
    VIEW = 'view'
    EDIT_VIEW = 'edit_view'
    NOTE_VIEW = 'note_view'
    EXPORT = 'export'
    ANALYSIS_VIEW = 'analysis_view'
    ACTIONS = [
        (VIEW, 'Abrió el expediente'),
        (EDIT_VIEW, 'Abrió un formulario de edición'),
        (NOTE_VIEW, 'Leyó una nota'),
        (EXPORT, 'Exportó el expediente a PDF'),
        (ANALYSIS_VIEW, 'Abrió el análisis de patrones'),
    ]
    DEDUPE_WINDOW = timedelta(minutes=5)

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.DO_NOTHING, db_constraint=False,
                             related_name='+')
    patient = models.ForeignKey(Patient, on_delete=models.DO_NOTHING, db_constraint=False, related_name='+')
    note = models.ForeignKey('patients.Note', on_delete=models.DO_NOTHING, db_constraint=False, related_name='+',
                             null=True, blank=True)
    action = models.CharField(max_length=20, choices=ACTIONS)
    # Contexto sin datos clínicos: opciones de exportación, "versión anterior de la foto", etc.
    detail = models.CharField(max_length=200, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['patient', 'created_at'])]

    def __str__(self):
        return f'{self.get_action_display()} · {self.created_at:%Y-%m-%d %H:%M}'

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionDenied('La bitácora de accesos no se puede modificar.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionDenied('La bitácora de accesos no se puede borrar.')

    @classmethod
    def record(cls, request, patient, action, note=None, detail=''):
        """Registra una lectura. Devuelve la fila creada, o None si era una repetición reciente."""
        from accounts.security import client_ip  # IP real detrás del proxy de Render

        if action != cls.EXPORT:
            recent = cls.objects.filter(
                user=request.user, patient=patient, action=action, note=note, detail=detail,
                created_at__gte=timezone.now() - cls.DEDUPE_WINDOW,
            )
            if recent.exists():
                return None
        return cls.objects.create(user=request.user, patient=patient, action=action, note=note,
                                  detail=detail[:200], ip_address=client_ip(request) or None)
