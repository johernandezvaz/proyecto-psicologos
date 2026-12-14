"""Aislamiento entre psicólogos (S2).

Regla única: un psicólogo solo ve y modifica lo que cuelga de sus propios pacientes.
Toda vista de la app `patients` hereda de PsychologistScopedMixin y obtiene sus datos con
`self.scope(...)`, `self.get_queryset()` o `self.get_patient()`. Un registro ajeno responde
404, igual que uno inexistente: no se revela que existe.

patients/tests/test_isolation.py comprueba que ninguna vista de la app se salte este mixin.
"""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ImproperlyConfigured
from django.shortcuts import get_object_or_404

from patients.models import (HouseholdMember, IgnoredTerm, MedicalHistory, Note, NoteTerm, Parent, Patient,
                             Sibling, Theme)

# Camino desde cada modelo hasta el psicólogo dueño.
OWNER_PATHS = {
    Patient: 'psychologist',
    Note: 'patient__psychologist',
    MedicalHistory: 'patient__psychologist',
    Parent: 'patient__psychologist',
    Sibling: 'patient__psychologist',
    HouseholdMember: 'patient__psychologist',
    NoteTerm: 'note__patient__psychologist',
    Theme: 'psychologist',
    IgnoredTerm: 'psychologist',
}


def owner_path(model):
    try:
        return OWNER_PATHS[model]
    except KeyError:
        # Mejor fallar al programar que exponer datos: un modelo nuevo debe declarar su dueño aquí.
        raise ImproperlyConfigured(
            f'{model.__name__} no tiene dueño declarado en patients.permissions.OWNER_PATHS.'
        ) from None


def scope_to(user, queryset):
    """Filtra cualquier queryset de un modelo clínico al psicólogo `user`."""
    if not user.is_authenticated:
        return queryset.none()
    return queryset.filter(**{owner_path(queryset.model): user})


class PsychologistScopedMixin(LoginRequiredMixin):
    """Exige sesión y limita las consultas al psicólogo en sesión.

    - En vistas genéricas con `model`, `get_queryset()` ya viene filtrado.
    - `scope(qs)` filtra cualquier otro queryset.
    - `get_patient()` devuelve el paciente de la URL (kwarg `pk` o `patient_pk`) o 404.
    """

    def scope(self, queryset):
        return scope_to(self.request.user, queryset)

    def get_queryset(self):
        parent = super()
        if hasattr(parent, 'get_queryset'):
            queryset = parent.get_queryset()
        elif getattr(self, 'model', None) is not None:
            queryset = self.model._default_manager.all()
        else:
            raise ImproperlyConfigured(f'{type(self).__name__} necesita `model` para usar get_queryset().')
        return self.scope(queryset)

    def get_patient(self, pk=None):
        if pk is None:
            pk = self.kwargs.get('patient_pk', self.kwargs.get('pk'))
        return get_object_or_404(self.scope(Patient.objects.all()), pk=pk)
