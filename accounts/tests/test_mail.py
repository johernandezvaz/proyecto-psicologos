"""Correo: siempre locmem en pruebas, remitente fijo, sin caídas ni datos sensibles en el log."""
import io
import smtplib
from unittest import mock

from django.conf import settings
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from accounts.mail import send_mail_template
from sigmundfiles.tests_settings import load_settings


class MailSettingsTests(SimpleTestCase):
    def test_tests_always_use_locmem(self):
        self.assertEqual(settings.EMAIL_BACKEND, 'django.core.mail.backends.locmem.EmailBackend')
        self.assertEqual(settings.EMAIL_TIMEOUT, 10)

    def test_production_without_email_vars_still_starts(self):
        result = load_settings(BUILD_PHASE='1', EMAIL_HOST='', EMAIL_PORT='', EMAIL_HOST_USER='',
                               EMAIL_HOST_PASSWORD='', DEFAULT_FROM_EMAIL='',
                               CHECK_EXPR='settings.EMAIL_MISSING_SETTINGS')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('EMAIL_HOST_PASSWORD', result.stdout)

    def test_backend_can_be_overridden(self):
        result = load_settings(BUILD_PHASE='1', EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend',
                               CHECK_EXPR='(settings.EMAIL_BACKEND, settings.EMAIL_MISSING_SETTINGS)')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("console.EmailBackend', [])", result.stdout)


class SendMailTemplateTests(SimpleTestCase):
    def test_sends_text_and_html_from_default_sender(self):
        result = send_mail_template('test_email', 'ana@example.test', {'sent_at': None})
        self.assertTrue(result.ok)
        message = mail.outbox[0]
        self.assertEqual(message.from_email, settings.DEFAULT_FROM_EMAIL)
        self.assertEqual(message.to, ['ana@example.test'])
        self.assertEqual(message.subject, 'Correo de prueba · SigmundFiles')
        self.assertIn('SigmundFiles', message.body)
        self.assertEqual(message.alternatives[0].mimetype, 'text/html')

    @override_settings(EMAIL_MISSING_SETTINGS=['EMAIL_HOST', 'EMAIL_HOST_PASSWORD'])
    def test_missing_settings_are_logged_by_name_only(self):
        with self.assertLogs('accounts.mail', 'ERROR') as logs:
            result = send_mail_template('test_email', 'ana@example.test')
        self.assertFalse(result.ok)
        self.assertEqual(mail.outbox, [])
        self.assertIn('EMAIL_HOST_PASSWORD', logs.output[0])

    @override_settings(EMAIL_HOST_PASSWORD='clave-super-secreta', EMAIL_HOST_USER='cuenta@example.test')
    def test_smtp_failure_never_raises_nor_logs_secrets_or_recipient(self):
        error = smtplib.SMTPAuthenticationError(535, b'5.7.8 clave-super-secreta not accepted for cuenta@example.test')
        with mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages', side_effect=error), \
                self.assertLogs('accounts.mail', 'ERROR') as logs:
            result = send_mail_template('test_email', 'destino@example.test', {'token_url': 'https://x/reset/abc/'})
        self.assertFalse(result.ok)
        logged = '\n'.join(logs.output)
        self.assertIn('SMTPAuthenticationError 535', logged)
        for secret in ('clave-super-secreta', 'cuenta@example.test', 'destino@example.test', '/reset/'):
            self.assertNotIn(secret, logged)
            self.assertNotIn(secret, result.error)

    def test_success_log_has_no_recipient(self):
        with self.assertLogs('accounts.mail', 'INFO') as logs:
            send_mail_template('test_email', 'ana@example.test')
        self.assertNotIn('ana@example.test', '\n'.join(logs.output))


class SendTestEmailCommandTests(SimpleTestCase):
    def test_sends_and_reports_success(self):
        out = io.StringIO()
        call_command('send_test_email', 'ana@example.test', stdout=out)
        self.assertIn('enviado', out.getvalue())
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn('paciente', mail.outbox[0].body.replace('información de tus pacientes', ''))

    def test_rejects_invalid_address(self):
        with self.assertRaises(CommandError):
            call_command('send_test_email', 'no-es-correo', stdout=io.StringIO())

    @override_settings(EMAIL_HOST_PASSWORD='clave-super-secreta')
    def test_reports_error_without_credentials(self):
        error = smtplib.SMTPAuthenticationError(535, b'clave-super-secreta rejected')
        with mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages', side_effect=error), \
                self.assertLogs('accounts.mail', 'ERROR'), self.assertRaises(CommandError) as ctx:
            call_command('send_test_email', 'ana@example.test', stdout=io.StringIO())
        self.assertIn('SMTPAuthenticationError', str(ctx.exception))
        self.assertNotIn('clave-super-secreta', str(ctx.exception))
