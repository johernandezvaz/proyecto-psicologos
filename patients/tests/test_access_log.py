"""Bitácora de accesos: append-only, registra aperturas y exportaciones con la IP real."""
from unittest import mock

from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings
from django.urls import reverse

from patients.models import AccessLog, Patient
from patients.tests.factories import PASSWORD, make_psychologist, make_record


@override_settings(TRUSTED_PROXY_COUNT=1)
class AccessLogTests(TestCase):
    def setUp(self):
        self.ana = make_psychologist('Ana')
        self.patient = make_record(self.ana, 'Propia')['patient']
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

    def test_every_tab_counts_as_opening(self):
        url = reverse('patient_detail', args=[self.patient.pk])
        for tab in ('', 'notas', 'cambios'):
            self.client.get(url, {'seccion': tab})
        self.assertEqual(AccessLog.objects.filter(action=AccessLog.VIEW).count(), 3)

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
