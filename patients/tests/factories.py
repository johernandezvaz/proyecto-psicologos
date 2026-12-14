"""Datos de prueba: un psicólogo con un expediente completo. Todo es ficticio."""
from datetime import date

from django.utils import timezone
from itertools import count

from accounts.legal import LEGAL_VERSION
from accounts.models import LegalAcceptance, Psychologist
from patients.models import HouseholdMember, MedicalHistory, Note, Parent, Patient, Sibling

PASSWORD = 'Prueba-segura-2026'
_seq = count(1)


def make_psychologist(name='Ana'):
    n = next(_seq)
    email = f'{name.lower()}{n}@example.test'
    user = Psychologist.objects.create_user(
        username=email, email=email, password=PASSWORD,
        first_name=name, last_name='Prueba', professional_license=f'90000{n:02d}',
        email_verified_at=timezone.now(),
    )
    # Ya aceptó la versión vigente del aviso de privacidad (si no, el middleware lo manda a aceptarla).
    LegalAcceptance.objects.create(user=user, version=LEGAL_VERSION)
    return user


def make_record(psychologist, first_name='Paciente'):
    """Paciente con historial, familia y una nota activa y otra archivada."""
    patient = Patient.objects.create(
        psychologist=psychologist, first_name=first_name, last_name='Ejemplo',
        birth_date=date(2015, 4, 2), gender='F',
    )
    MedicalHistory.objects.create(patient=patient, asthma_allergies='A')
    parent = Parent.objects.create(patient=patient, name='Madre de ejemplo')
    sibling = Sibling.objects.create(patient=patient, name='Hermano de ejemplo')
    member = HouseholdMember.objects.create(patient=patient, name='Abuela de ejemplo', relationship='Abuela')
    note = Note.objects.create(patient=patient, content='Nota confidencial de prueba.')
    archived = Note.objects.create(patient=patient, content='Nota archivada de prueba.')
    Note.objects.filter(pk=archived.pk).update(archived_at=timezone.now())
    archived.refresh_from_db()
    return {
        'patient': patient, 'parent': parent, 'sibling': sibling, 'member': member,
        'note': note, 'archived': archived,
    }
