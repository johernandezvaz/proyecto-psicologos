"""Pestaña "Historial de cambios": quién cambió qué y cuándo, legible, paginada, aislada y sin campos internos."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse

from patients.changes import patient_changes
from patients.models import Note
from patients.tests.factories import PASSWORD, make_psychologist, make_record


class ChangesTabTests(TestCase):
    def setUp(self):
        self.ana = make_psychologist('Ana')
        self.record = make_record(self.ana, 'Propia')
        self.patient = self.record['patient']
        self.client.login(username=self.ana.email, password=PASSWORD)
        self.url = reverse('patient_detail', args=[self.patient.pk])

    def edit_patient(self, **data):
        base = {'first_name': self.patient.first_name, 'last_name': 'Ejemplo', 'birth_date': '2015-04-02',
                'gender': 'F', 'voluntary_assistance': 'on'}
        return self.client.post(reverse('patient_edit', args=[self.patient.pk]), {**base, **data})

    def test_tab_is_separate_from_medical_history(self):
        response = self.client.get(self.url, {'seccion': 'cambios'})
        self.assertContains(response, 'Historial de cambios')
        self.assertContains(response, '?seccion=historial')  # la pestaña médica sigue igual
        self.assertEqual(response.context['tab'], 'cambios')

    def test_shows_who_what_and_when_in_spanish(self):
        self.edit_patient(phone='5551234567', marital_status='C')
        response = self.client.get(self.url, {'seccion': 'cambios'})
        entry = response.context['changes_page'][0]
        self.assertEqual(entry.action, 'changed')
        self.assertEqual(entry.who, 'Ana Prueba')
        labels = {change.label: (change.old, change.new) for change in entry.changes}
        self.assertEqual(labels['Teléfono'], ('—', '5551234567'))
        self.assertEqual(labels['Estado civil'], ('—', 'Casado/a'))
        self.assertContains(response, 'Modificó')
        self.assertContains(response, 'Ana Prueba')

    def test_covers_medical_history_family_and_notes(self):
        sections = {entry.section for entry in patient_changes(self.patient)}
        self.assertTrue({'Datos personales', 'Historial médico', 'Familia · padre o tutor', 'Familia · hermano(a)',
                         'Familia · vive en el hogar', 'Nota de sesión'} <= sections)

    def test_medical_answers_use_question_text_and_choice_labels(self):
        history = self.patient.medical_history
        history.asthma_allergies = 'N'
        history.save()
        entry = next(e for e in patient_changes(self.patient) if e.section == 'Historial médico' and e.changes)
        self.assertEqual((entry.changes[0].label, entry.changes[0].old, entry.changes[0].new),
                         ('¿Ha tenido asma o alergias?', 'Presente', 'Nunca'))

    def test_deleted_family_member_and_archived_note_appear(self):
        self.record['sibling'].delete()
        note = self.record['note']
        note.archived_at = note.created_at
        note.save()
        actions = {(e.section, e.action) for e in patient_changes(self.patient)}
        self.assertIn(('Familia · hermano(a)', 'deleted'), actions)
        self.assertIn(('Nota de sesión', 'archived'), actions)

    def test_patient_archive_and_restore_appear(self):
        self.client.post(reverse('patient_archive', args=[self.patient.pk]), {'reason': 'Alta'})
        self.client.post(reverse('patient_restore', args=[self.patient.pk]))
        entries = patient_changes(self.patient)
        self.assertEqual([e.action for e in entries[:2]], ['restored', 'archived'])
        self.assertEqual(entries[1].changes[0].new, 'Alta')

    def test_same_timestamp_keeps_chronological_order(self):
        from unittest import mock
        frozen = self.patient.created_at + timedelta(days=1)
        with mock.patch('simple_history.models.timezone.now', return_value=frozen):
            self.patient.archived_at, self.patient.archive_reason = frozen, 'Alta'
            self.patient.save()
            self.patient.archived_at, self.patient.archive_reason = None, ''
            self.patient.save()
        self.assertEqual([e.action for e in patient_changes(self.patient)[:2]], ['restored', 'archived'])

    def test_never_shows_internal_fields_paths_or_hashes(self):
        self.patient.photo = 'patient_photos/secreto-interno.jpg'
        self.patient.save()
        response = self.client.get(self.url, {'seccion': 'cambios'})
        html = response.content.decode().split('id="changes-title"')[1].split('</section>')[0]
        for forbidden in ('secreto-interno', 'patient_photos', 'history_id', 'pbkdf2', 'updated_at',
                          'psychologist_id', 'Archived at'):
            self.assertNotIn(forbidden, html)
        photo = next(c for c in response.context['changes_page'][0].changes if c.label == 'Foto')
        self.assertEqual(photo.new, 'actualizada')

    def test_long_text_is_shortened(self):
        note = self.record['note']
        note.content = 'x' * 500
        note.save()
        change = next(e for e in patient_changes(self.patient) if e.action == 'changed' and e.section == 'Nota de sesión')
        self.assertLess(len(change.changes[0].new), 210)

    def test_is_paginated(self):
        for n in range(25):
            self.edit_patient(phone=f'55500000{n:02d}')
        first = self.client.get(self.url, {'seccion': 'cambios'})
        self.assertEqual(len(first.context['changes_page']), 20)
        self.assertTrue(first.context['changes_page'].has_next())
        second = self.client.get(self.url, {'seccion': 'cambios', 'pagina': 2})
        self.assertEqual(second.context['changes_page'].number, 2)
        self.assertEqual(self.client.get(self.url, {'seccion': 'cambios', 'pagina': 'x'}).status_code, 200)

    def test_read_only(self):
        response = self.client.get(self.url, {'seccion': 'cambios'})
        panel = response.content.decode().split('id="changes-title"')[1]
        self.assertNotIn('<form', panel.split('</section>')[0])

    def test_other_psychologist_cannot_see_history(self):
        beto = make_psychologist('Beto')
        self.client.force_login(beto)
        response = self.client.get(self.url, {'seccion': 'cambios'})
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, 'Madre de ejemplo', status_code=404)

    def test_history_only_includes_this_patient(self):
        other = make_record(self.ana, 'Segunda')
        other['parent'].name = 'Solo del otro expediente'
        other['parent'].save()
        Note.objects.create(patient=other['patient'], content='Del otro')
        before = len(patient_changes(self.patient))
        mine = make_record(self.ana, 'Tercera')  # otro paciente más no altera este historial
        self.assertEqual(len(patient_changes(self.patient)), before)
        self.assertNotIn('Solo del otro expediente', {e.subject for e in patient_changes(self.patient)})
        self.assertTrue(mine)
