"""T16 y T18: /admin/ apagado por defecto y fechas según la hora de México, no la del servidor."""
import importlib
from datetime import datetime, timezone as dt_timezone
from unittest import mock

from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import NoReverseMatch, clear_url_caches, reverse

from patients.forms.notes import NoteForm
from patients.models import Patient
from patients.tests.factories import make_psychologist
import sigmundfiles.urls

# 03:00 UTC del 13 de diciembre = 21:00 del 12 de diciembre en Ciudad de México.
LATE_NIGHT_UTC = datetime(2026, 12, 13, 3, 0, tzinfo=dt_timezone.utc)


def reload_urls():
    clear_url_caches()
    importlib.reload(sigmundfiles.urls)


class AdminDisabledByDefaultTests(SimpleTestCase):
    def tearDown(self):
        reload_urls()

    def test_admin_is_not_mounted(self):
        with self.assertRaises(NoReverseMatch):
            reverse('admin:index')

    @override_settings(ADMIN_ENABLED=True)
    def test_admin_can_be_enabled(self):
        reload_urls()
        self.assertEqual(reverse('admin:index'), '/admin/')


@mock.patch('django.utils.timezone.now', return_value=LATE_NIGHT_UTC)
class LocalDateTests(TestCase):
    def test_note_for_tomorrow_in_utc_is_still_future_in_mexico(self, _now):
        form = NoteForm(data={'session_date': '2026-12-13', 'content': 'Nota.'})
        self.assertFalse(form.is_valid())
        self.assertIn('session_date', form.errors)
        self.assertTrue(NoteForm(data={'session_date': '2026-12-12', 'content': 'Nota.'}).is_valid())

    def test_age_uses_local_date(self, _now):
        patient = Patient(psychologist=make_psychologist(), first_name='A', last_name='B',
                          birth_date=datetime(2014, 12, 13).date(), gender='F')
        self.assertEqual(patient.age, 11)  # en México aún no cumple 12
