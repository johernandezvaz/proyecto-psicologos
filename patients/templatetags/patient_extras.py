
from django import template
from django.utils import timezone

from patients.models import MedicalHistory

register = template.Library()


@register.filter
def get_choice_display(obj, field_name):
    """Etiqueta (Nunca / Pasado / Presente) de una respuesta del historial médico.
    Uso: {{ medical_history|get_choice_display:"asthma_allergies" }}"""
    value = getattr(obj, field_name, '')
    return dict(MedicalHistory.CONDITION_CHOICES).get(value, value)


@register.filter
def years_since(value):
    """Años cumplidos desde una fecha (edad de un familiar). Vacío si no hay fecha."""
    if not value:
        return ''
    today = timezone.localdate()
    return today.year - value.year - ((today.month, today.day) < (value.month, value.day))
