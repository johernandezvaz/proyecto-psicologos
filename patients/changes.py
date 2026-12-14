"""Historial de cambios del expediente, leído de django-simple-history (solo lectura).

Cada campo que se muestra está en FIELDS con su etiqueta en español: lo que no está ahí (ids,
fechas internas, rutas de archivos, el psicólogo dueño…) nunca aparece. Las diferencias se calculan
en memoria comparando cada versión con la anterior del mismo registro, sin consultas extra.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime

from django.utils import timezone
from django.utils.formats import date_format

from patients.constants import MEDICAL_HISTORY_QUESTIONS
from patients.models import HouseholdMember, MedicalHistory, Note, Parent, Patient, Sibling

ACTIONS = {'+': 'created', '~': 'changed', '-': 'deleted'}
LONG_TEXT = 200  # caracteres que se muestran de un texto largo antes de cortarlo
FILE_FIELDS = {'photo', 'image'}
IMAGE_KINDS = {Patient: 'foto', Note: 'nota'}  # segmento de URL de patient_history_image

FIELDS = {
    Patient: {
        'first_name': 'Nombre', 'last_name': 'Apellidos', 'birth_date': 'Fecha de nacimiento',
        'gender': 'Género', 'birthplace': 'Lugar de nacimiento', 'education_level': 'Escolaridad',
        'marital_status': 'Estado civil', 'email': 'Correo electrónico', 'phone': 'Teléfono',
        'address': 'Dirección', 'religion': 'Religión', 'voluntary_assistance': 'Asistencia voluntaria',
        'photo': 'Foto', 'archive_reason': 'Motivo de la baja',
    },
    MedicalHistory: {q['id']: q['text'] for q in MEDICAL_HISTORY_QUESTIONS},
    Parent: {
        'name': 'Nombre', 'birth_date': 'Fecha de nacimiento', 'education_level': 'Escolaridad',
        'occupation': 'Ocupación', 'pathological_history': 'Antecedentes',
    },
    Sibling: {
        'name': 'Nombre', 'birth_date': 'Fecha de nacimiento', 'education_level': 'Escolaridad',
        'pathological_history': 'Antecedentes', 'has_addictions': 'Adicciones',
    },
    HouseholdMember: {'name': 'Nombre', 'relationship': 'Parentesco', 'medical_history': 'Antecedentes'},
    Note: {
        'session_date': 'Fecha de la sesión', 'duration_minutes': 'Duración (minutos)',
        'content': 'Contenido', 'image': 'Imagen',
    },
}

SECTIONS = {
    Patient: 'Datos personales', MedicalHistory: 'Historial médico', Parent: 'Familia · padre o tutor',
    Sibling: 'Familia · hermano(a)', HouseholdMember: 'Familia · vive en el hogar', Note: 'Nota de sesión',
}


@dataclass
class Change:
    label: str
    old: str
    new: str
    # Imágenes: history_id de la versión con la imagen anterior y con la nueva (None si no había).
    # La plantilla enlaza a patient_history_image, que vuelve a comprobar el dueño y lo registra.
    image_kind: str = ''
    old_version: int | None = None
    new_version: int | None = None


@dataclass
class Entry:
    when: datetime
    who: str
    section: str
    subject: str
    action: str
    changes: list = field(default_factory=list)
    order: int = 0  # history_id: desempata entradas con la misma fecha (resolución del reloj)


def _display(model, name, value):
    if value in (None, ''):
        return '—'
    django_field = model._meta.get_field(name)
    if django_field.choices:
        return str(dict(django_field.flatchoices).get(value, value))
    if isinstance(value, bool):
        return 'Sí' if value else 'No'
    if isinstance(value, datetime):
        return date_format(timezone.localtime(value), 'j M Y, H:i')
    if isinstance(value, date):
        return date_format(value, 'j \\d\\e F \\d\\e Y').lower()
    text = ' '.join(str(value).split())
    return text if len(text) <= LONG_TEXT else text[:LONG_TEXT].rstrip() + '…'


def _changes(model, previous, current):
    changes = []
    for name, label in FIELDS[model].items():
        old, new = getattr(previous, name), getattr(current, name)
        if old == new or (old in (None, '') and new in (None, '')):
            continue
        if name in FILE_FIELDS:  # nunca la ruta del archivo
            old_text, new_text = ('Sí' if old else '—'), ('actualizada' if new else 'eliminada')
            changes.append(Change(
                label, old_text, new_text, image_kind=IMAGE_KINDS[model],
                old_version=previous.history_id if old else None,
                new_version=current.history_id if new else None,
            ))
            continue
        old_text, new_text = _display(model, name, old), _display(model, name, new)
        changes.append(Change(label, old_text, new_text))
    return changes


def _who(record):
    user = record.history_user
    if user is None:
        return 'Sistema'
    return user.get_full_name() or user.email


def _subject(model, record):
    if model is Note:
        return 'Nota del ' + date_format(record.session_date, 'j \\d\\e F \\d\\e Y').lower()
    if model in (Parent, Sibling, HouseholdMember):
        return record.name
    return ''


def _action(model, record, previous):
    action = ACTIONS[record.history_type]
    if action != 'changed' or previous is None:
        return action
    archived_field = 'archived_at'
    was, now = getattr(previous, archived_field, None), getattr(record, archived_field, None)
    if model in (Patient, Note) and bool(was) != bool(now):
        return 'archived' if now else 'restored'
    return action


def _records(patient):
    yield Patient, Patient.history.filter(id=patient.pk)
    for model in (MedicalHistory, Parent, Sibling, HouseholdMember, Note):
        yield model, model.history.filter(patient_id=patient.pk)


def patient_changes(patient):
    """Todas las entradas del expediente, de la más reciente a la más antigua."""
    entries = []
    for model, queryset in _records(patient):
        by_object = defaultdict(list)
        for record in queryset.select_related('history_user').order_by('history_date', 'history_id'):
            by_object[record.id].append(record)
        for versions in by_object.values():
            previous = None
            for record in versions:
                action = _action(model, record, previous)
                changes = _changes(model, previous, record) if action == 'changed' and previous else []
                if action == 'changed' and not changes:
                    previous = record
                    continue  # guardado sin cambios visibles (p. ej. solo updated_at)
                if action == 'archived' and model is Patient and record.archive_reason:
                    changes = [Change('Motivo de la baja', '—', _display(model, 'archive_reason', record.archive_reason))]
                entries.append(Entry(
                    when=record.history_date, who=_who(record), section=SECTIONS[model],
                    subject=_subject(model, record), action=action, changes=changes, order=record.history_id,
                ))
                previous = record
    entries.sort(key=lambda entry: (entry.when, entry.order), reverse=True)
    return entries
