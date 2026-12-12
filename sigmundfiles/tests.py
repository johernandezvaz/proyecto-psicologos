"""Almacenamiento privado en Cloudinary, con la API simulada (las pruebas no salen a internet)."""
from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.core.files.base import ContentFile
from django.test import SimpleTestCase, override_settings

from sigmundfiles.media_storage import PrivateCloudinaryStorage

CONFIG = {'cloud_name': 'demo', 'api_key': '123456789012345', 'api_secret': 'x' * 27,
          'folder': 'sigmundfiles', 'url_ttl': 600}


@override_settings(CLOUDINARY=CONFIG)
class PrivateCloudinaryStorageTests(SimpleTestCase):
    def setUp(self):
        self.storage = PrivateCloudinaryStorage()

    @mock.patch('sigmundfiles.media_storage.cloudinary.uploader.upload')
    def test_upload_is_private_and_hides_original_name(self, upload):
        upload.side_effect = lambda f, public_id, **kw: {'public_id': public_id, 'format': 'jpg'}
        name = self.storage.save('patient_photos/juan_perez.jpg', ContentFile(b'img', name='juan_perez.jpg'))
        self.assertTrue(name.startswith('sigmundfiles/patient_photos/'))
        self.assertNotIn('juan', name)
        self.assertEqual(upload.call_args.kwargs['type'], 'private')

    @mock.patch('sigmundfiles.media_storage.time.time', return_value=1_000_000)
    def test_url_is_signed_and_expires(self, _time):
        url = self.storage.url('sigmundfiles/patient_photos/abc.jpg')
        query = parse_qs(urlparse(url).query)
        self.assertEqual(query['expires_at'], ['1000600'])
        self.assertIn('signature', query)
        self.assertEqual(query['type'], ['private'])
        self.assertNotIn('res.cloudinary.com/demo/image/upload', url)

    @mock.patch('sigmundfiles.media_storage.cloudinary.uploader.destroy')
    def test_delete_removes_private_resource(self, destroy):
        self.storage.delete('sigmundfiles/patient_photos/abc.jpg')
        destroy.assert_called_once_with('sigmundfiles/patient_photos/abc', invalidate=True,
                                        resource_type='image', type='private')
