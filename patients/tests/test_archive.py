"""Baja de pacientes: archiva (nunca borra), sale de lista y búsqueda, solo lectura, restaurable y aislada."""
from django.test import TestCase
from django.urls import reverse

from patients.models import Note, Patient
from patients.tests.factories import PASSWORD, make_psychologist, make_record


class ArchiveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = make_psychologist('Ana')
        cls.beto = make_psychologist('Beto')

    def setUp(self):
        self.mine = make_record(self.ana, first_name='Activa')
        self.gone = make_record(self.ana, first_name='Baja')
        self.other = make_record(self.beto, first_name='Ajena')
        self.client.login(username=self.ana.email, password=PASSWORD)

    def archive(self, patient, reason=''):
        return self.client.post(reverse('patient_archive', args=[patient.pk]), {'reason': reason})

    def test_confirm_page_is_a_confirm_dialog_with_cancel_focused(self):
        response = self.client.get(reverse('patient_archive', args=[self.gone['patient'].pk]))
        self.assertContains(response, 'confirm-dialog')
        self.assertContains(response, 'class="btn btn-outline" autofocus>Cancelar')
        self.assertContains(response, '<title>Dar de baja · SigmundFiles</title>', html=False)

    def test_archive_keeps_everything_and_records_reason(self):
        patient = self.gone['patient']
        response = self.archive(patient, 'Alta terapéutica')
        self.assertRedirects(response, reverse('patient_list'))
        patient.refresh_from_db()
        self.assertTrue(patient.is_archived)
        self.assertEqual(patient.archive_reason, 'Alta terapéutica')
        self.assertTrue(Note.objects.filter(patient=patient).exists())
        self.assertEqual(patient.parents.count(), 1)
        self.assertEqual(patient.history.first().history_change_reason, 'Baja')

    def test_get_does_not_archive(self):
        self.client.get(reverse('patient_archive', args=[self.gone['patient'].pk]))
        self.assertFalse(Patient.objects.get(pk=self.gone['patient'].pk).is_archived)

    def test_archived_leave_list_search_and_dashboard(self):
        self.archive(self.gone['patient'])
        response = self.client.get(reverse('patient_list'))
        self.assertEqual(list(response.context['patients']), [self.mine['patient']])
        self.assertContains(response, 'Ver archivados (1)')
        search = self.client.get(reverse('patient_list'), {'q': 'Baja'})
        self.assertEqual(search.context['paginator'].count, 0)
        dashboard = self.client.get(reverse('dashboard'))
        self.assertEqual(dashboard.context['patient_count'], 1)
        self.assertNotIn(self.gone['note'], list(dashboard.context['recent_notes']))

    def test_archived_filter_lists_and_searches_only_archived(self):
        self.archive(self.gone['patient'])
        response = self.client.get(reverse('patient_list'), {'archivados': '1'})
        self.assertEqual(list(response.context['patients']), [self.gone['patient']])
        search = self.client.get(reverse('patient_list'), {'archivados': '1', 'q': 'Activa'})
        self.assertEqual(search.context['paginator'].count, 0)

    def test_archived_record_is_read_only(self):
        patient = self.gone['patient']
        self.archive(patient)
        detail = self.client.get(reverse('patient_detail', args=[patient.pk]))
        self.assertContains(detail, 'Restaurar paciente')
        self.assertNotContains(detail, reverse('patient_edit', args=[patient.pk]))
        self.assertNotContains(detail, reverse('note_create', args=[patient.pk]))
        for url in (reverse('patient_edit', args=[patient.pk]), reverse('note_create', args=[patient.pk])):
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), reverse('patient_detail', args=[patient.pk]))
        post = self.client.post(reverse('patient_edit', args=[patient.pk]),
                                {'first_name': 'Cambiado', 'last_name': 'X', 'birth_date': '2015-04-02', 'gender': 'F'})
        self.assertEqual(post.status_code, 302)
        patient.refresh_from_db()
        self.assertEqual(patient.first_name, 'Baja')
        note = self.gone['note']
        self.assertEqual(self.client.get(reverse('note_edit', args=[note.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('note_archive', args=[note.pk])).status_code, 404)

    def test_restore(self):
        patient = self.gone['patient']
        self.archive(patient, 'Cambio de ciudad')
        response = self.client.post(reverse('patient_restore', args=[patient.pk]))
        self.assertRedirects(response, reverse('patient_detail', args=[patient.pk]))
        patient.refresh_from_db()
        self.assertFalse(patient.is_archived)
        self.assertEqual(patient.archive_reason, '')
        self.assertIn(patient, self.client.get(reverse('patient_list')).context['patients'])

    def test_restore_requires_post(self):
        self.archive(self.gone['patient'])
        self.assertEqual(self.client.get(reverse('patient_restore', args=[self.gone['patient'].pk])).status_code, 405)

    # ---------- Aislamiento ----------

    def test_cannot_archive_other_patient(self):
        patient = self.other['patient']
        self.assertEqual(self.client.get(reverse('patient_archive', args=[patient.pk])).status_code, 404)
        self.assertEqual(self.archive(patient).status_code, 404)
        patient.refresh_from_db()
        self.assertFalse(patient.is_archived)

    def test_cannot_see_or_restore_other_archived_patient(self):
        patient = self.other['patient']
        Patient.objects.filter(pk=patient.pk).update(archived_at='2026-01-01T00:00:00Z')
        listing = self.client.get(reverse('patient_list'), {'archivados': '1'})
        self.assertNotIn(patient, list(listing.context['patients']))
        self.assertEqual(listing.context['archived_count'], 0)
        self.assertEqual(self.client.get(reverse('patient_list'), {'archivados': '1', 'q': 'Ajena'})
                         .context['paginator'].count, 0)
        self.assertEqual(self.client.get(reverse('patient_detail', args=[patient.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('patient_restore', args=[patient.pk])).status_code, 404)
        patient.refresh_from_db()
        self.assertTrue(patient.is_archived)

    def test_anonymous_cannot_archive_or_restore(self):
        self.client.logout()
        pk = self.gone['patient'].pk
        for url in (reverse('patient_archive', args=[pk]), reverse('patient_restore', args=[pk])):
            with self.subTest(url=url):
                response = self.client.post(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response['Location'].startswith(reverse('login')))
        self.assertFalse(Patient.objects.get(pk=pk).is_archived)


class AccountDeletionProtectionTests(TestCase):
    """T4: borrar una cuenta con pacientes no puede llevarse sus expedientes en cascada."""

    def test_deleting_a_psychologist_with_patients_fails(self):
        from django.db.models import ProtectedError

        ana = make_psychologist('Ana')
        record = make_record(ana, 'Propia')
        with self.assertRaises(ProtectedError):
            ana.delete()
        self.assertTrue(Patient.objects.filter(pk=record['patient'].pk).exists())
        self.assertEqual(Note.objects.filter(patient=record['patient']).count(), 2)

    def test_psychologist_without_patients_can_be_deleted(self):
        beto = make_psychologist('Beto')
        beto.delete()
        self.assertFalse(type(beto).objects.filter(pk=beto.pk).exists())
