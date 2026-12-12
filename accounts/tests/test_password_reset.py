"""Recuperación de contraseña (U2): mismo mensaje siempre, límites de envío, enlace de un uso."""
import re
from datetime import timedelta
from unittest import mock

from django.contrib.auth.tokens import default_token_generator
from django.conf import settings
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.models import PasswordResetRequest
from patients.tests.factories import PASSWORD, make_psychologist
from sigmundfiles.log_redaction import redact

NEW_PASSWORD = 'Otra-clave-larga-2026'


def reset_link(body):
    return re.search(r'https?://testserver(/accounts/reset/\S+/\S+/)', body).group(1)


@override_settings(TRUSTED_PROXY_COUNT=0)
class PasswordResetFlowTests(TestCase):
    def setUp(self):
        self.user = make_psychologist()

    def request(self, email, ip='198.51.100.1'):
        return self.client.post(reverse('password_reset'), {'email': email}, REMOTE_ADDR=ip)

    def test_login_links_to_reset(self):
        self.assertContains(self.client.get(reverse('login')), reverse('password_reset'))

    def test_same_response_whether_or_not_account_exists(self):
        known = self.request(self.user.email.upper())
        unknown = self.request('nadie@example.test')
        self.assertRedirects(known, reverse('password_reset_done'))
        self.assertRedirects(unknown, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])

    def test_email_is_branded_has_no_clinical_data_and_one_hour_link(self):
        self.request(self.user.email)
        message = mail.outbox[0]
        self.assertIn('60 minutos', message.body)
        self.assertIn('SigmundFiles', message.alternatives[0].content)
        self.assertNotIn('Paciente', message.body)

    def test_full_flow_resets_password_and_link_is_single_use(self):
        self.request(self.user.email)
        link = reset_link(mail.outbox[0].body)
        form_page = self.client.get(link, follow=True)
        self.assertContains(form_page, 'Crea una contraseña nueva')
        done = self.client.post(form_page.redirect_chain[-1][0],
                                {'new_password1': NEW_PASSWORD, 'new_password2': NEW_PASSWORD}, follow=True)
        self.assertRedirects(done, reverse('login'))
        self.assertContains(done, 'Contraseña actualizada')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        self.assertContains(self.client.get(link, follow=True), 'El enlace ya no sirve')

    def test_link_expires_after_one_hour(self):
        self.assertEqual(settings.PASSWORD_RESET_TIMEOUT, 3600)
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        later = default_token_generator._now() + timedelta(hours=1, minutes=1)
        with mock.patch.object(type(default_token_generator), '_now', return_value=later):
            response = self.client.get(reverse('password_reset_confirm', args=[uid, token]), follow=True)
        self.assertContains(response, 'El enlace ya no sirve')

    def test_reset_closes_every_open_session(self):
        other_device = self.client_class()
        other_device.login(username=self.user.email, password=PASSWORD)
        self.assertEqual(other_device.get(reverse('dashboard')).status_code, 200)
        self.request(self.user.email)
        form_page = self.client.get(reset_link(mail.outbox[0].body), follow=True)
        self.client.post(form_page.redirect_chain[-1][0], {'new_password1': NEW_PASSWORD, 'new_password2': NEW_PASSWORD})
        self.assertRedirects(other_device.get(reverse('dashboard')),
                             reverse('login') + '?next=' + reverse('dashboard'), fetch_redirect_response=False)

    def test_three_requests_per_email_per_hour(self):
        for n in range(5):
            self.request(self.user.email, ip=f'198.51.100.{n + 10}')
        self.assertEqual(len(mail.outbox), 3)

    def test_limit_per_email_counts_unknown_addresses_too_with_same_response(self):
        responses = [self.request('nadie@example.test', ip=f'198.51.100.{n + 10}') for n in range(5)]
        self.assertTrue(all(r.status_code == 302 for r in responses))
        self.assertEqual(PasswordResetRequest.objects.count(), 5)
        self.assertFalse(PasswordResetRequest.objects.filter(email_digest__contains='nadie').exists())

    def test_ten_requests_per_ip_per_hour(self):
        for n in range(10):
            self.assertEqual(self.request(f'otro{n}@example.test').status_code, 302)
        blocked = self.request(self.user.email)
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, 'Demasiadas solicitudes', status_code=429)
        self.assertEqual(mail.outbox, [])

    def test_old_requests_do_not_count(self):
        for _ in range(3):
            self.request(self.user.email)
        PasswordResetRequest.objects.update(created_at=timezone.now() - timedelta(minutes=61))
        self.assertEqual(PasswordResetRequest.objects.count(), 3)
        self.request(self.user.email)
        self.assertEqual(PasswordResetRequest.objects.count(), 4)
        self.assertEqual(len(mail.outbox), 4)

    @override_settings(EMAIL_MISSING_SETTINGS=['EMAIL_HOST'])
    def test_missing_email_config_shows_generic_page(self):
        with self.assertLogs('accounts.mail', 'ERROR'):
            response = self.request(self.user.email)
        self.assertRedirects(response, reverse('password_reset_done'))

    @override_settings(EMAIL_ASYNC=True)
    def test_sending_does_not_wait_for_smtp(self):
        with mock.patch('accounts.mail.threading.Thread') as thread:
            self.request(self.user.email)
        thread.return_value.start.assert_called_once()
        self.assertEqual(mail.outbox, [])


@override_settings(TRUSTED_PROXY_COUNT=0)
class PasswordResetLoggingTests(TestCase):
    """Cada solicitud deja en el log por qué se envió o no, sin el correo ni la IP."""

    def setUp(self):
        self.user = make_psychologist()

    def logs_for(self, email, level='INFO', ip='198.51.100.1'):
        with self.assertLogs('accounts.password_reset', level) as logs:
            self.client.post(reverse('password_reset'), {'email': email}, REMOTE_ADDR=ip)
        text = '\n'.join(logs.output)
        self.assertNotIn(email, text)
        self.assertNotIn(ip, text)
        return text

    def test_logs_sending(self):
        self.assertIn('enviando enlace', self.logs_for(self.user.email))

    def test_logs_unknown_account(self):
        self.assertIn('no hay una cuenta activa', self.logs_for('nadie@example.test'))

    def test_logs_per_email_limit(self):
        for _ in range(3):
            self.client.post(reverse('password_reset'), {'email': self.user.email}, REMOTE_ADDR='198.51.100.9')
        self.assertIn('ya tuvo 3 solicitudes', self.logs_for(self.user.email, 'WARNING'))

    def test_logs_per_ip_limit(self):
        for n in range(10):
            self.client.post(reverse('password_reset'), {'email': f'otro{n}@example.test'}, REMOTE_ADDR='198.51.100.1')
        self.assertIn('límite de 10 solicitudes por IP', self.logs_for(self.user.email, 'WARNING'))


class AccessLogRedactionTests(TestCase):
    def test_reset_token_is_removed_from_access_logs(self):
        line = 'GET /accounts/reset/MQ/cv3x5k-0123456789abcdef/ HTTP/1.1'
        self.assertEqual(redact(line), 'GET /accounts/reset/MQ/[token]/ HTTP/1.1')
        self.assertEqual(redact('/accounts/reset/MQ/set-password/'), '/accounts/reset/MQ/set-password/')
        self.assertEqual(redact('/patients/1/'), '/patients/1/')
