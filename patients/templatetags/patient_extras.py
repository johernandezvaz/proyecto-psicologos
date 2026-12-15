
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


@register.filter
def avatar_tint(pk):
    """Tinte del avatar (1–5) por hash estable del id; nunca del nombre (DESIGN.md › Avatares).
    Solo presentación: sin consultas. Uso: class="avatar avatar--tint-{{ patient.pk|avatar_tint }}"."""
    try:
        value = int(pk)
    except (TypeError, ValueError):
        return 1
    # Hash entero de Knuth: ids consecutivos no comparten tinte en secuencia.
    return (value * 2654435761 % 2**32) % 5 + 1
