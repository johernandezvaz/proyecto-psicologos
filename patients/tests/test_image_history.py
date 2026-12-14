"""T2: las versiones anteriores de una imagen se ven desde el historial de cambios, con el mismo
aislamiento que el expediente y registro en la bitácora."""
from django.core.files.base import ContentFile
from django.test import TestCase
from django.urls import reverse

from patients.changes import patient_changes
from patients.models import AccessLog, Note, Patient
from patients.tests.factories import make_psychologist, make_record


class ImageHistoryTests(TestCase):
    def setUp(self):
        self.ana = make_psychologist('Ana')
        self.record = make_record(self.ana, 'Propia')
        self.patient = self.record['patient']
        self.note = self.record['note']
        self.patient.photo.save('foto-1.jpg', ContentFile(b'uno'))
        self.patient.photo.save('foto-2.jpg', ContentFile(b'dos'))
        self.note.image.save('dibujo-1.png', ContentFile(b'uno'))
        self.note.image = None
        self.note.save()
        self.client.force_login(self.ana)

    def image_change(self, label):
        for entry in patient_changes(self.patient):
            for change in entry.changes:
                if change.label == label:
                    return change
        raise AssertionError(f'Sin cambio de {label}')

    def test_changes_link_to_both_versions_of_a_replaced_photo(self):
        change = self.image_change('Foto')
        self.assertEqual(change.image_kind, 'foto')
        old = Patient.history.get(history_id=change.old_version)
        new = Patient.history.get(history_id=change.new_version)
        self.assertNotEqual(old.photo, new.photo)
        response = self.client.get(reverse('patient_detail', args=[self.patient.pk]), {'seccion': 'cambios'})
        self.assertContains(response, reverse('patient_history_image',
                                              args=[self.patient.pk, 'foto', change.old_version]))
        self.assertNotContains(response, old.photo)  # nunca la ruta del archivo

    def test_removed_note_image_can_still_be_seen_and_is_logged(self):
        change = self.image_change('Imagen')
        self.assertIsNone(change.new_version)
        url = reverse('patient_history_image', args=[self.patient.pk, 'nota', change.old_version])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        version = Note.history.get(history_id=change.old_version)
        self.assertContains(response, version.image)  # la URL del storage lleva el nombre
        self.assertContains(response, '<title>Expediente · SigmundFiles</title>', html=False)
        log = AccessLog.objects.get(action=AccessLog.NOTE_VIEW)
        self.assertEqual((log.patient_id, log.note_id), (self.patient.pk, self.note.pk))

    def test_photo_version_is_logged_as_record_view(self):
        change = self.image_change('Foto')
        self.client.get(reverse('patient_history_image', args=[self.patient.pk, 'foto', change.old_version]))
        self.assertTrue(AccessLog.objects.filter(action=AccessLog.VIEW,
                                                 detail='Foto del historial de cambios').exists())

    def test_other_psychologist_gets_404_and_nothing_is_logged(self):
        change = self.image_change('Foto')
        self.client.force_login(make_psychologist('Beto'))
        url = reverse('patient_history_image', args=[self.patient.pk, 'foto', change.old_version])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertFalse(AccessLog.objects.exists())

    def test_version_of_another_patient_is_404(self):
        mine = make_record(self.ana, 'Otra')['patient']
        change = self.image_change('Foto')
        url = reverse('patient_history_image', args=[mine.pk, 'foto', change.old_version])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_version_without_image_or_bad_kind_is_404(self):
        no_image = Note.history.filter(id=self.note.pk, image='').first()
        self.assertEqual(self.client.get(reverse(
            'patient_history_image', args=[self.patient.pk, 'nota', no_image.history_id])).status_code, 404)
        change = self.image_change('Foto')
        self.assertEqual(self.client.get(reverse(
            'patient_history_image', args=[self.patient.pk, 'otro', change.old_version])).status_code, 404)
