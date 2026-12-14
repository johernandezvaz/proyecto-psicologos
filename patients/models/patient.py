from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords

from accounts.models import Psychologist


class PatientQuerySet(models.QuerySet):
    def active(self):
        return self.filter(archived_at__isnull=True)

    def archived(self):
        return self.filter(archived_at__isnull=False)


class Patient(models.Model):
    """Expediente clínico. "Dar de baja" lo archiva (archived_at): nunca se borra, porque la
    NOM-004-SSA3-2012 obliga a conservarlo. Archivado sale de la lista y la búsqueda y queda de solo lectura."""
    GENDER_CHOICES = [
        ('M', 'Masculino'),
        ('F', 'Femenino'),
        ('O', 'Otro'),
    ]
    
    MARITAL_STATUS_CHOICES = [
        ('S', 'Soltero/a'),
        ('C', 'Casado/a'),
        ('D', 'Divorciado/a'),
        ('V', 'Viudo/a'),
    ]

    # PROTECT: borrar una cuenta con pacientes falla. Los expedientes se conservan al menos 5 años
    # (NOM-004); antes de borrar una cuenta hay que decidir qué pasa con ellos.
    psychologist = models.ForeignKey(Psychologist, on_delete=models.PROTECT, related_name='patients')
    photo = models.ImageField(upload_to='patient_photos/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Datos personales. Solo nombre, apellidos, fecha de nacimiento y género son obligatorios:
    # el resto se completa después, para no bloquear la primera cita (DESIGN.md › alta progresiva).
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    birth_date = models.DateField()
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    birthplace = models.CharField(max_length=200, blank=True)
    education_level = models.CharField(max_length=100, blank=True)
    marital_status = models.CharField(max_length=1, choices=MARITAL_STATUS_CHOICES, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    religion = models.CharField(max_length=100, blank=True)
    voluntary_assistance = models.BooleanField(default=True)

    archived_at = models.DateTimeField('dado de baja el', null=True, blank=True, db_index=True)
    archive_reason = models.CharField('motivo de la baja', max_length=300, blank=True)

    objects = PatientQuerySet.as_manager()
    history = HistoricalRecords()

    @property
    def is_archived(self):
        return self.archived_at is not None

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def age(self):
        today = timezone.localdate()
        return today.year - self.birth_date.year - ((today.month, today.day) < (self.birth_date.month, self.birth_date.day))