from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import models

from patients.models.patient import Patient


class AppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionDenied('La bitácora de accesos no se puede modificar.')

    def delete(self):
        raise PermissionDenied('La bitácora de accesos no se puede borrar.')


class AccessLog(models.Model):
    """Bitácora append-only: cada apertura o exportación de un expediente.

    - Solo se agregan filas: modificar o borrar lanza PermissionDenied y, en PostgreSQL, un trigger
      (migración 0007) rechaza UPDATE, DELETE y TRUNCATE aunque se use SQL directo.
    - Las FK no tienen restricción en la base: la bitácora sobrevive aunque se borre un usuario o paciente.
    - Sin pantalla todavía (ver docs/SECURITY_CHECKLIST.md).
    """
    VIEW = 'view'
    EXPORT = 'export'
    ACTIONS = [(VIEW, 'Abrió el expediente'), (EXPORT, 'Exportó el expediente a PDF')]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.DO_NOTHING, db_constraint=False,
                             related_name='+')
    patient = models.ForeignKey(Patient, on_delete=models.DO_NOTHING, db_constraint=False, related_name='+')
    action = models.CharField(max_length=10, choices=ACTIONS)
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
    def record(cls, request, patient, action):
        from accounts.security import client_ip  # IP real detrás del proxy de Render

        return cls.objects.create(user=request.user, patient=patient, action=action,
                                  ip_address=client_ip(request) or None)
