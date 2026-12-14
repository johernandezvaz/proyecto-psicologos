"""T2/T9: las imágenes del expediente se conservan mientras el historial las referencie, y el comando
solo borra lo que no está en ninguna tabla. Cloudinary simulado."""
import io
from unittest import mock

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from patients.media import is_referenced, referenced_names
from patients.models import Note, Patient
from patients.tests.factories import make_psychologist, make_record
from sigmundfiles.media_storage import PrivateCloudinaryStorage

CONFIG = {'cloud_name': 'demo', 'api_key': '123456789012345', 'api_secret': 'x' * 27,
          'folder': 'sigmundfiles', 'url_ttl': 300}


class ImageRetentionTests(TestCase):
    def setUp(self):
        self.record = make_record(make_psychologist())
        patient = self.record['patient']
        patient.photo.save('foto.jpg', ContentFile(b'foto'))
        self.record['note'].image.save('dibujo.png', ContentFile(b'dibujo'))
        self.photo, self.image = patient.photo.name, self.record['note'].image.name

    def test_deleting_rows_keeps_files_referenced_by_history(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.record['patient'].delete()
        self.assertTrue(default_storage.exists(self.photo))
        self.assertTrue(default_storage.exists(self.image))

    def test_replaced_and_removed_images_stay_referenced(self):
        note = self.record['note']
        note.image.save('otro.png', ContentFile(b'otro'))
        patient = self.record['patient']
        patient.photo = None
        patient.save()
        self.assertTrue(is_referenced(self.image))
        self.assertTrue(is_referenced(self.photo))
        self.assertTrue(default_storage.exists(self.image))
        self.assertTrue(default_storage.exists(self.photo))
        self.assertLessEqual({self.image, self.photo, note.image.name}, referenced_names())

    def test_unreferenced_file_is_deleted_on_commit(self):
        with mock.patch('patients.media.is_referenced', return_value=False), \
                self.captureOnCommitCallbacks(execute=True):
            self.record['note'].delete()
        self.assertFalse(default_storage.exists(self.image))

    def test_files_survive_until_commit(self):
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            Note.objects.filter(pk=self.record['note'].pk).delete()
        self.assertTrue(default_storage.exists(self.image))
        self.assertEqual(len(callbacks), 1)

    def test_storage_error_does_not_break_delete(self):
        with mock.patch('patients.media.is_referenced', return_value=False), \
                mock.patch.object(type(default_storage._wrapped), 'delete', side_effect=OSError('red')), \
                self.assertLogs('patients.media', 'ERROR'), \
                self.captureOnCommitCallbacks(execute=True):
            self.record['note'].delete()
        self.assertFalse(Note.objects.filter(pk=self.record['note'].pk).exists())


@override_settings(CLOUDINARY=CONFIG, USE_CLOUDINARY=True)
class CleanupOrphanMediaTests(TestCase):
    def setUp(self):
        patient = make_record(make_psychologist())['patient']
        Patient.objects.filter(pk=patient.pk).update(photo='sigmundfiles/patient_photos/usada.jpg')
        # Una foto reemplazada: ya no está en la fila viva, solo en el historial.
        Patient.history.filter(id=patient.pk).update(photo='sigmundfiles/patient_photos/anterior.jpg')
        self.storage = PrivateCloudinaryStorage()
        patcher = mock.patch('patients.management.commands.cleanup_orphan_media.default_storage', self.storage)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.resources = mock.patch('sigmundfiles.media_storage.cloudinary.api.resources', return_value={
            'resources': [
                {'public_id': 'sigmundfiles/patient_photos/usada', 'format': 'jpg',
                 'created_at': '2026-01-01T00:00:00Z'},
                {'public_id': 'sigmundfiles/patient_photos/huerfana', 'format': 'jpg',
                 'created_at': '2026-01-01T00:00:00Z'},
                {'public_id': 'sigmundfiles/patient_photos/anterior', 'format': 'jpg',
                 'created_at': '2026-01-01T00:00:00Z'},
                {'public_id': 'sigmundfiles/notes_images/recien', 'format': 'png',
                 'created_at': '2999-01-01T00:00:00Z'},  # demasiado reciente: se respeta
            ]}).start()
        self.addCleanup(mock.patch.stopall)

    def run_command(self, *args):
        out = io.StringIO()
        call_command('cleanup_orphan_media', *args, stdout=out)
        return out.getvalue()

    @mock.patch('sigmundfiles.media_storage.cloudinary.api.delete_resources')
    def test_lists_orphans_without_deleting(self, delete_resources):
        output = self.run_command()
        self.assertIn('sigmundfiles/patient_photos/huerfana.jpg', output)
        self.assertNotIn('usada', output)
        self.assertNotIn('anterior', output)  # solo la referencia el historial: se conserva
        self.assertNotIn('recien', output)
        delete_resources.assert_not_called()

    @mock.patch('sigmundfiles.media_storage.cloudinary.api.delete_resources')
    def test_delete_flag_removes_only_orphans(self, delete_resources):
        self.run_command('--delete')
        delete_resources.assert_called_once_with(
            ['sigmundfiles/patient_photos/huerfana'], invalidate=True, resource_type='image', type='private')

    @override_settings(USE_CLOUDINARY=False)
    def test_requires_cloudinary(self):
        with self.assertRaises(CommandError):
            self.run_command()
