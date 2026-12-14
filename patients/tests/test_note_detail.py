"""U1/U3: lectura de una nota separada del editor, también archivadas y de pacientes dados de baja."""
from django.core.files.base import ContentFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from patients.models import AccessLog, Patient
from patients.tests.factories import make_psychologist, make_record


class NoteDetailTests(TestCase):
    def setUp(self):
        self.ana = make_psychologist('Ana')
        self.record = make_record(self.ana, 'Propia')
        self.note, self.archived = self.record['note'], self.record['archived']
        self.client.force_login(self.ana)

    def url(self, note):
        return reverse('note_detail', args=[note.pk])

    def test_active_note_shows_everything_and_offers_edit_and_archive(self):
        self.note.duration_minutes = 50
        self.note.save()
        response = self.client.get(self.url(self.note))
        self.assertContains(response, 'Nota confidencial de prueba.')
        self.assertContains(response, '50 min')
        self.assertContains(response, reverse('note_edit', args=[self.note.pk]))
        self.assertContains(response, reverse('note_archive', args=[self.note.pk]))
        self.assertContains(response, '<title>Nota de sesión · SigmundFiles</title>', html=False)
        log = AccessLog.objects.get()
        self.assertEqual((log.action, log.note), (AccessLog.NOTE_VIEW, self.note))

    def test_archived_note_is_read_only_with_its_image(self):
        self.archived.image.save('dibujo.png', ContentFile(b'dibujo'))
        response = self.client.get(self.url(self.archived))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Nota archivada de prueba.')
        self.assertContains(response, self.archived.image.url)
        self.assertNotContains(response, reverse('note_edit', args=[self.archived.pk]))
        self.assertContains(response, reverse('note_restore', args=[self.archived.pk]))

    def test_note_of_archived_patient_is_read_only(self):
        Patient.objects.filter(pk=self.record['patient'].pk).update(archived_at=timezone.now())
        response = self.client.get(self.url(self.note))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'solo lectura')
        self.assertNotContains(response, reverse('note_edit', args=[self.note.pk]))
        self.assertNotContains(response, reverse('note_archive', args=[self.note.pk]))
        self.assertNotContains(response, reverse('note_restore', args=[self.note.pk]))

    def test_foreign_note_is_404_and_not_logged(self):
        self.client.force_login(make_psychologist('Beto'))
        self.assertEqual(self.client.get(self.url(self.note)).status_code, 404)
        self.assertFalse(AccessLog.objects.exists())

    def test_open_note_links_go_to_the_reader(self):
        detail = reverse('patient_detail', args=[self.record['patient'].pk])
        for response in (
            self.client.get(detail, {'seccion': 'notas'}),
            self.client.get(detail, {'seccion': 'notas', 'archivadas': '1'}),
            self.client.get(reverse('dashboard')),
        ):
            self.assertNotContains(response, reverse('note_edit', args=[self.note.pk]))
            self.assertNotContains(response, reverse('note_edit', args=[self.archived.pk]))
        self.assertContains(self.client.get(reverse('dashboard')), self.url(self.note))
