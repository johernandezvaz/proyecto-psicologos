"""Bitácora de accesos: append-only, registra aperturas y exportaciones con la IP real."""
from datetime import timedelta
from unittest import mock

from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from patients.models import AccessLog, Patient
from patients.tests.factories import PASSWORD, make_psychologist, make_record


@override_settings(TRUSTED_PROXY_COUNT=1)
class AccessLogTests(TestCase):
    def setUp(self):
        self.ana = make_psychologist('Ana')
        self.record = make_record(self.ana, 'Propia')
        self.patient = self.record['patient']
        self.other = make_record(make_psychologist('Beto'), 'Ajena')['patient']
        self.client.force_login(self.ana)
        # Render agrega la IP del cliente al final de X-Forwarded-For; lo anterior lo controla el cliente.
        self.proxy = {'HTTP_X_FORWARDED_FOR': '10.0.0.66, 203.0.113.7', 'REMOTE_ADDR': '10.1.1.1'}

    def test_opening_a_record_is_logged_with_real_ip(self):
        self.client.get(reverse('patient_detail', args=[self.patient.pk]), **self.proxy)
        log = AccessLog.objects.get()
        self.assertEqual((log.user, log.patient, log.action), (self.ana, self.patient, AccessLog.VIEW))
        self.assertEqual(log.ip_address, '203.0.113.7')
        self.assertIsNotNone(log.created_at)

    def test_tabs_within_five_minutes_count_once(self):
        url = reverse('patient_detail', args=[self.patient.pk])
        for tab in ('', 'notas', 'cambios', 'accesos'):
            self.client.get(url, {'seccion': tab})
        self.assertEqual(AccessLog.objects.filter(action=AccessLog.VIEW).count(), 1)

    def test_same_reading_after_five_minutes_is_logged_again(self):
        url = reverse('patient_detail', args=[self.patient.pk])
        self.client.get(url)
        later = timezone.now() + timedelta(minutes=6)
        with mock.patch('django.utils.timezone.now', return_value=later):
            self.client.get(url)
        self.assertEqual(AccessLog.objects.filter(action=AccessLog.VIEW).count(), 2)

    def test_edit_forms_are_logged_per_section_on_get_only(self):
        url = reverse('patient_edit', args=[self.patient.pk])
        for section in ('datos', 'historial', 'familia'):
            self.assertEqual(self.client.get(url, {'seccion': section}).status_code, 200)
        logs = AccessLog.objects.filter(action=AccessLog.EDIT_VIEW)
        self.assertEqual(sorted(logs.values_list('detail', flat=True)),
                         ['Datos personales', 'Familia', 'Historial médico'])
        self.client.post(url + '?seccion=historial', {})
        self.assertEqual(logs.count(), 3)

    def test_note_editor_is_logged_with_the_note(self):
        self.client.get(reverse('note_edit', args=[self.record['note'].pk]))
        log = AccessLog.objects.get(action=AccessLog.NOTE_VIEW)
        self.assertEqual((log.patient, log.note), (self.patient, self.record['note']))

    def test_foreign_note_editor_logs_nothing(self):
        foreign_note = self.other.notes.first()
        self.assertEqual(self.client.get(reverse('note_edit', args=[foreign_note.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('patient_edit', args=[self.other.pk])).status_code, 404)
        self.assertFalse(AccessLog.objects.exists())

    @mock.patch('patients.views.patient.render_record_pdf', return_value=b'%PDF-1.7')
    def test_every_export_is_logged(self, render):
        url = reverse('patient_export', args=[self.patient.pk])
        self.client.post(url, {'password': PASSWORD})
        self.client.post(url, {'password': PASSWORD})
        self.assertEqual(AccessLog.objects.filter(action=AccessLog.EXPORT).count(), 2)

    def test_access_tab_lists_the_log(self):
        url = reverse('patient_detail', args=[self.patient.pk])
        self.client.get(reverse('note_edit', args=[self.record['note'].pk]), **self.proxy)
        response = self.client.get(url, {'seccion': 'accesos'}, **self.proxy)
        self.assertContains(response, 'Leyó una nota')
        self.assertContains(response, 'Abrió el expediente')
        self.assertContains(response, '203.0.113.7')
        self.assertEqual(response.context['access_page'].paginator.count, 2)

    def test_other_psychologist_cannot_see_the_log(self):
        self.client.get(reverse('patient_detail', args=[self.patient.pk]))
        self.client.force_login(self.other.psychologist)
        response = self.client.get(reverse('patient_detail', args=[self.patient.pk]), {'seccion': 'accesos'})
        self.assertEqual(response.status_code, 404)
        activity = self.client.get(reverse('account_activity'))
        self.assertEqual(list(activity.context['record_accesses']), [])

    @mock.patch('patients.views.patient.render_record_pdf', return_value=b'%PDF-1.7')
    def test_export_is_logged_only_when_it_happens(self, render):
        url = reverse('patient_export', args=[self.patient.pk])
        self.client.get(url)
        self.client.post(url, {'password': 'equivocada'})
        self.assertFalse(AccessLog.objects.filter(action=AccessLog.EXPORT).exists())
        self.client.post(url, {'password': PASSWORD}, **self.proxy)
        log = AccessLog.objects.get(action=AccessLog.EXPORT)
        self.assertEqual((log.user, log.patient, log.ip_address), (self.ana, self.patient, '203.0.113.7'))

    def test_foreign_or_anonymous_access_logs_nothing(self):
        self.assertEqual(self.client.get(reverse('patient_detail', args=[self.other.pk])).status_code, 404)
        self.client.logout()
        self.client.get(reverse('patient_detail', args=[self.patient.pk]))
        self.assertFalse(AccessLog.objects.exists())

    def test_other_pages_are_not_logged(self):
        self.client.get(reverse('patient_list'))
        self.client.get(reverse('dashboard'))
        self.assertFalse(AccessLog.objects.exists())

    def test_is_append_only(self):
        self.client.get(reverse('patient_detail', args=[self.patient.pk]))
        log = AccessLog.objects.get()
        log.action = AccessLog.EXPORT
        with self.assertRaises(PermissionDenied):
            log.save()
        with self.assertRaises(PermissionDenied):
            log.delete()
        with self.assertRaises(PermissionDenied):
            AccessLog.objects.all().update(action=AccessLog.EXPORT)
        with self.assertRaises(PermissionDenied):
            AccessLog.objects.filter(pk=log.pk).delete()
        self.assertEqual(AccessLog.objects.get().action, AccessLog.VIEW)

    def test_log_survives_patient_deletion(self):
        self.client.get(reverse('patient_detail', args=[self.patient.pk]))
        Patient.objects.filter(pk=self.patient.pk).delete()
        self.assertEqual(AccessLog.objects.count(), 1)
        self.assertEqual(AccessLog.objects.get().patient_id, self.patient.pk)


class AccountActivityTests(TestCase):
    def setUp(self):
        self.ana = make_psychologist('Ana')
        self.beto = make_psychologist('Beto')
        self.patient = make_record(self.ana, 'Propia')['patient']
        self.client.force_login(self.ana)

    def test_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('account_activity'))
        self.assertEqual(response.status_code, 302)

    def test_shows_own_logins_failures_and_record_accesses(self):
        from axes.models import AccessFailureLog, AccessLog as LoginLog

        common = {'user_agent': 'Navegador de prueba', 'http_accept': '*/*', 'path_info': '/accounts/login/'}
        LoginLog.objects.create(username=self.ana.email, ip_address='198.51.100.1', **common)
        LoginLog.objects.create(username=self.beto.email, ip_address='198.51.100.99', **common)
        AccessFailureLog.objects.create(username=self.ana.email, ip_address='198.51.100.2', locked_out=True,
                                        **common)
        self.client.get(reverse('patient_detail', args=[self.patient.pk]))

        response = self.client.get(reverse('account_activity'))
        self.assertContains(response, '198.51.100.1')
        self.assertContains(response, '198.51.100.2')
        self.assertContains(response, 'Bloqueado 15 minutos')
        self.assertNotContains(response, '198.51.100.99')
        self.assertEqual([a.patient for a in response.context['record_accesses']], [self.patient])
        self.assertNotContains(response, '<title>Propia', html=False)
