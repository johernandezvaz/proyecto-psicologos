"""T17: las imágenes subidas se reducen a 2048 px y pierden EXIF y GPS antes de guardarse."""
import io

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from PIL import Image

from patients.images import MAX_SIDE, sanitize_image
from patients.models import Patient
from patients.tests.factories import PASSWORD, make_psychologist

GPS_IFD = 0x8825
ORIENTATION = 0x0112


def jpeg_with_gps(size=(3000, 1000), orientation=None):
    image = Image.new('RGB', size, 'navy')
    exif = Image.Exif()
    exif[0x010F] = 'Fabricante del celular'
    exif[0x0132] = '2026:01:01 10:00:00'
    exif.get_ifd(GPS_IFD).update({1: 'N', 2: (25.0, 40.0, 0.0), 3: 'W', 4: (100.0, 18.0, 0.0)})
    if orientation:
        exif[ORIENTATION] = orientation
    buffer = io.BytesIO()
    image.save(buffer, 'JPEG', exif=exif, comment=b'Juan Perez')
    return SimpleUploadedFile('juan_perez.jpg', buffer.getvalue(), 'image/jpeg')


def reopen(upload):
    upload.seek(0)
    image = Image.open(io.BytesIO(upload.read()))
    image.load()
    return image


class SanitizeImageTests(SimpleTestCase):
    def test_strips_exif_and_gps(self):
        source = reopen(jpeg_with_gps())
        self.assertTrue(source.getexif().get_ifd(GPS_IFD))  # la prueba parte de una foto con GPS

        clean = reopen(sanitize_image(jpeg_with_gps()))
        self.assertEqual(dict(clean.getexif()), {})
        self.assertFalse(clean.getexif().get_ifd(GPS_IFD))
        self.assertNotIn('exif', clean.info)
        self.assertNotIn('comment', clean.info)

    def test_limits_longest_side_and_keeps_aspect(self):
        clean = reopen(sanitize_image(jpeg_with_gps((3000, 1000))))
        self.assertEqual(clean.size, (MAX_SIDE, 683))

    def test_small_images_are_not_enlarged(self):
        self.assertEqual(reopen(sanitize_image(jpeg_with_gps((400, 300)))).size, (400, 300))

    def test_orientation_is_applied_before_dropping_exif(self):
        # Orientación 6 = girada 90°: sin aplicarla, la foto quedaría de lado.
        self.assertEqual(reopen(sanitize_image(jpeg_with_gps((300, 100), orientation=6))).size, (100, 300))

    def test_original_name_is_dropped(self):
        self.assertEqual(sanitize_image(jpeg_with_gps()).name, 'imagen.jpg')

    def test_transparent_png_stays_png(self):
        buffer = io.BytesIO()
        Image.new('RGBA', (50, 50), (0, 0, 0, 0)).save(buffer, 'PNG')
        clean = sanitize_image(SimpleUploadedFile('dibujo.png', buffer.getvalue(), 'image/png'))
        self.assertEqual((clean.name, reopen(clean).mode), ('imagen.png', 'RGBA'))

    def test_rejects_non_images(self):
        with self.assertRaises(ValidationError):
            sanitize_image(SimpleUploadedFile('x.jpg', b'no es una imagen', 'image/jpeg'))

    def test_rejects_other_formats(self):
        buffer = io.BytesIO()
        Image.new('RGB', (10, 10)).save(buffer, 'GIF')
        with self.assertRaises(ValidationError):
            sanitize_image(SimpleUploadedFile('x.gif', buffer.getvalue(), 'image/gif'))


class UploadThroughFormTests(TestCase):
    def test_patient_photo_is_saved_clean(self):
        user = make_psychologist()
        self.client.login(username=user.email, password=PASSWORD)
        self.client.post(reverse('patient_create'), {
            'first_name': 'Mariana', 'last_name': 'López', 'birth_date': '2014-03-02', 'gender': 'F',
            'photo': jpeg_with_gps(),
        })
        patient = Patient.objects.get()
        self.assertNotIn('juan', patient.photo.name)
        with patient.photo.open('rb') as stored:
            image = Image.open(stored)
            image.load()
        self.assertEqual(max(image.size), MAX_SIDE)
        self.assertEqual(dict(image.getexif()), {})
