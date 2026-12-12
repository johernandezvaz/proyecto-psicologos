from django.db import models
from simple_history.models import HistoricalRecords
from patients.models.patient import Patient

class MedicalHistory(models.Model):
    CONDITION_CHOICES = [
        ('N', 'Nunca'),
        ('P', 'Pasado'),
        ('A', 'Presente'),
    ]

    # Respuesta vacía = sin capturar. Se permite guardar el historial a medias.
    patient = models.OneToOneField(Patient, on_delete=models.CASCADE, related_name='medical_history')
    asthma_allergies = models.CharField(max_length=1, choices=CONDITION_CHOICES, blank=True)
    frequent_colds = models.CharField(max_length=1, choices=CONDITION_CHOICES, blank=True)
    epilepsy_seizures = models.CharField(max_length=1, choices=CONDITION_CHOICES, blank=True)
    febrile_seizures = models.CharField(max_length=1, choices=CONDITION_CHOICES, blank=True)
    manias = models.CharField(max_length=1, choices=CONDITION_CHOICES, blank=True)
    head_injuries = models.CharField(max_length=1, choices=CONDITION_CHOICES, blank=True)
    surgeries_hospitalizations = models.CharField(max_length=1, choices=CONDITION_CHOICES, blank=True)
    vision_problems = models.CharField(max_length=1, choices=CONDITION_CHOICES, blank=True)
    appetite_problems = models.CharField(max_length=1, choices=CONDITION_CHOICES, blank=True)
    history = HistoricalRecords()