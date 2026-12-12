"""Almacenamiento privado en Cloudinary, con la API simulada (las pruebas no salen a internet)."""
from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.core.files.base import ContentFile
from django.test import SimpleTestCase, override_settings

from sigmundfiles.media_storage import PrivateCloudinaryStorage, clear_url_cache

CONFIG = {'cloud_name': 'demo', 'api_key': '123456789012345', 'api_secret': 'x' * 27,
          'folder': 'sigmundfiles', 'url_ttl': 600}


@override_settings(CLOUDINARY=CONFIG)
class PrivateCloudinaryStorageTests(SimpleTestCase):
    def setUp(self):
        clear_url_cache()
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

    def test_signed_url_is_reused_while_valid(self):
        """T15: la misma URL entre páginas permite que el navegador cachee la imagen."""
        name = 'sigmundfiles/patient_photos/abc.jpg'
        with mock.patch('sigmundfiles.media_storage.time.time', return_value=1_000_000):
            first = self.storage.url(name)
        with mock.patch('sigmundfiles.media_storage.time.time', return_value=1_000_000 + 400):
            self.assertEqual(self.storage.url(name), first)  # quedan 200 s > margen de 60 s
        with mock.patch('sigmundfiles.media_storage.time.time', return_value=1_000_000 + 560):
            renewed = self.storage.url(name)  # quedan 40 s: se firma otra
        self.assertNotEqual(renewed, first)
        self.assertEqual(parse_qs(urlparse(renewed).query)['expires_at'], ['1001160'])

    @mock.patch('sigmundfiles.media_storage.cloudinary.uploader.destroy')
    def test_delete_forgets_cached_url(self, _destroy):
        name = 'sigmundfiles/patient_photos/abc.jpg'
        with mock.patch('sigmundfiles.media_storage.time.time', return_value=1_000_000):
            first = self.storage.url(name)
            self.storage.delete(name)
        with mock.patch('sigmundfiles.media_storage.time.time', return_value=1_000_001):
            self.assertNotEqual(self.storage.url(name), first)

    @mock.patch('sigmundfiles.media_storage.cloudinary.api.resources')
    def test_list_resources_follows_pages(self, resources):
        resources.side_effect = [
            {'resources': [{'public_id': 'sigmundfiles/a', 'format': 'jpg', 'created_at': 'x'}],
             'next_cursor': 'c2'},
            {'resources': [{'public_id': 'sigmundfiles/b', 'format': 'png', 'created_at': 'y'}]},
        ]
        names = [r['name'] for r in self.storage.list_resources()]
        self.assertEqual(names, ['sigmundfiles/a.jpg', 'sigmundfiles/b.png'])
        self.assertEqual(resources.call_args_list[0].kwargs['prefix'], 'sigmundfiles/')
        self.assertEqual(resources.call_args_list[0].kwargs['type'], 'private')
        self.assertEqual(resources.call_args_list[1].kwargs['next_cursor'], 'c2')

    @mock.patch('sigmundfiles.media_storage.cloudinary.api.delete_resources')
    def test_delete_many_in_batches_of_100(self, delete_resources):
        self.storage.delete_many([f'sigmundfiles/notes_images/{i}.jpg' for i in range(150)])
        self.assertEqual([len(c.args[0]) for c in delete_resources.call_args_list], [100, 50])
        self.assertEqual(delete_resources.call_args.kwargs['type'], 'private')
