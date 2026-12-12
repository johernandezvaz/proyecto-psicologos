"""Exportación del expediente a PDF: reautenticación, aislamiento, no-store y contenido."""
import importlib.util
import unittest
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from patients import export
from patients.tests.factories import PASSWORD, make_psychologist, make_record

AXES = ['axes.backends.AxesStandaloneBackend', 'django.contrib.auth.backends.ModelBackend']
FAKE_PDF = b'%PDF-1.7 prueba'


def weasyprint_available():
    if importlib.util.find_spec('weasyprint') is None:
        return False
    try:
        import weasyprint  # noqa: F401 - falla con OSError si faltan Pango/HarfBuzz (p. ej. en Windows)
    except OSError:
        return False
    return True


@mock.patch('patients.views.patient.render_record_pdf', return_value=FAKE_PDF)
class ExportViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = make_psychologist('Ana')
        cls.mine = make_record(cls.ana, 'Propia')
        cls.other = make_record(make_psychologist('Beto'), 'Ajena')

    def setUp(self):
        self.client.force_login(self.ana)
        self.url = reverse('patient_export', args=[self.mine['patient'].pk])

    def test_detail_has_export_button(self, render):
        self.assertContains(self.client.get(reverse('patient_detail', args=[self.mine['patient'].pk])), self.url)

    def test_get_asks_for_password_and_does_not_export(self, render):
        response = self.client.get(self.url)
        self.assertContains(response, 'confirma tu contraseña')
        render.assert_not_called()

    def test_wrong_password_does_not_export(self, render):
        response = self.client.post(self.url, {'password': 'equivocada'})
        self.assertContains(response, 'La contraseña no es correcta.')
        render.assert_not_called()

    def test_correct_password_returns_pdf_not_stored(self, render):
        response = self.client.post(self.url, {'password': PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('no-store', response['Cache-Control'])
        self.assertIn('attachment;', response['Content-Disposition'])
        self.assertNotIn('Propia', response['Content-Disposition'])
        self.assertEqual(response.content, FAKE_PDF)
        render.assert_called_once_with(self.mine['patient'], self.ana)

    def test_archived_patient_can_be_exported(self, render):
        self.mine['patient'].__class__.objects.filter(pk=self.mine['patient'].pk).update(archived_at='2026-01-01T00:00:00Z')
        self.assertEqual(self.client.post(self.url, {'password': PASSWORD}).status_code, 200)

    def test_render_failure_shows_generic_error(self, render):
        render.side_effect = export.ExportError
        response = self.client.post(self.url, {'password': PASSWORD})
        self.assertContains(response, 'No se pudo generar el PDF')

    def test_other_patient_is_404_even_with_password(self, render):
        url = reverse('patient_export', args=[self.other['patient'].pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {'password': PASSWORD}).status_code, 404)
        render.assert_not_called()

    def test_anonymous_goes_to_login(self, render):
        self.client.logout()
        response = self.client.post(self.url, {'password': PASSWORD})
        self.assertTrue(response['Location'].startswith(reverse('login')))
        render.assert_not_called()

    @override_settings(AUTHENTICATION_BACKENDS=AXES, TRUSTED_PROXY_COUNT=0)
    def test_password_guessing_is_limited_by_axes(self, render):
        for _ in range(4):
            self.client.post(self.url, {'password': 'equivocada'})
        response = self.client.post(self.url, {'password': 'equivocada'})
        self.assertEqual(response.status_code, 429)
        self.assertNotIn('_auth_user_id', self.client.session)
        render.assert_not_called()


class ExportContentTests(TestCase):
    def setUp(self):
        self.ana = make_psychologist('Ana')
        self.record = make_record(self.ana, 'Propia')

    def test_html_has_sections_footer_and_only_active_notes(self):
        context = export.build_context(self.record['patient'], self.ana)
        html = export.render_to_string('patients/export/record.html', context)
        for text in ('Datos personales', 'Historial médico', 'Familia', 'Notas de sesión', 'Madre de ejemplo',
                     'Nota confidencial de prueba.', 'Confidencial · Exportado el', self.ana.get_full_name()):
            self.assertIn(text, html)
        self.assertNotIn('Nota archivada de prueba.', html)
        self.assertNotIn('<script', html)

    def test_fetcher_blocks_anything_outside_static(self):
        self.assertTrue(export.is_allowed_url(export.STYLESHEET.as_uri()))
        for url in ('https://example.com/x.css', 'http://169.254.169.254/latest', 'file:///etc/passwd',
                    'data:text/css,body{}', (export.STATIC_DIR / '..' / 'manage.py').resolve().as_uri(),
                    'file://servidor/static/css/tokens.css'):
            with self.subTest(url=url):
                self.assertFalse(export.is_allowed_url(url))

    @unittest.skipUnless(weasyprint_available(), 'WeasyPrint necesita Pango (se prueba en Docker/CI).')
    def test_real_pdf_is_generated_in_memory(self):
        pdf = export.render_record_pdf(self.record['patient'], self.ana)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertGreater(len(pdf), 2000)
