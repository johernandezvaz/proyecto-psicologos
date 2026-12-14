"""T7: la cuenta queda inactiva hasta confirmar el correo con un enlace de un solo uso (24 h)."""
import re
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Psychologist, VerificationEmailRequest
from accounts.verification import token_generator
from patients.tests.factories import PASSWORD, make_psychologist
from sigmundfiles.log_redaction import redact

REGISTRATION = {
    'first_name': 'Ana', 'last_name': 'Ruiz', 'email': 'ana.ruiz@example.test',
    'professional_license': '7654321', 'password1': PASSWORD, 'password2': PASSWORD, 'accept_legal': 'on',
}


def link_in(message):
    return re.search(r'https?://\S+/accounts/verify/\S+/\S+/', message.body).group(0)


@override_settings(TRUSTED_PROXY_COUNT=0)
class EmailVerificationTests(TestCase):
    def register(self, **extra):
        return self.client.post(reverse('register'), {**REGISTRATION, **extra})

    def test_registration_sends_link_and_account_stays_inactive(self):
        self.register()
        user = Psychologist.objects.get()
        self.assertFalse(user.is_active)
        self.assertIsNone(user.email_verified_at)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['ana.ruiz@example.test'])
        self.assertIn('/accounts/verify/', mail.outbox[0].body)

    def test_link_activates_once(self):
        self.register()
        link = link_in(mail.outbox[0])
        response = self.client.get(link)
        self.assertRedirects(response, reverse('login'), fetch_redirect_response=False)
        user = Psychologist.objects.get()
        self.assertTrue(user.is_active)
        self.assertIsNotNone(user.email_verified_at)
        login = self.client.post(reverse('login'), {'username': user.email, 'password': PASSWORD})
        self.assertRedirects(login, reverse('dashboard'), fetch_redirect_response=False)
        # Ya usado: no vuelve a activar nada, solo avisa.
        self.client.logout()
        again = self.client.get(link)
        self.assertRedirects(again, reverse('login'), fetch_redirect_response=False)

    def test_link_expires_after_24_hours(self):
        self.register()
        link = link_in(mail.outbox[0])
        later = timezone.now() + timedelta(hours=24, minutes=1)
        with mock.patch.object(type(token_generator), '_now', return_value=later.replace(tzinfo=None)):
            response = self.client.get(link)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Psychologist.objects.get().is_active)

    def test_tampered_link_is_rejected(self):
        self.register()
        link = link_in(mail.outbox[0])
        self.assertEqual(self.client.get(link[:-3] + 'xx/').status_code, 400)
        self.assertEqual(self.client.get(reverse('verify_email', args=['zzz', 'abc-def'])).status_code, 400)

    def test_unverified_login_is_refused_with_a_hint_only_with_the_right_password(self):
        self.register()
        wrong = self.client.post(reverse('login'), {'username': REGISTRATION['email'], 'password': 'otra'})
        self.assertContains(wrong, 'El correo o la contraseña no son correctos.')
        right = self.client.post(reverse('login'), {'username': REGISTRATION['email'], 'password': PASSWORD})
        self.assertContains(right, 'Tu cuenta aún no está activa')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_resend_gives_the_same_answer_whatever_the_account(self):
        self.register()
        verified = make_psychologist('Beto')
        mail.outbox.clear()
        for email in (REGISTRATION['email'], verified.email, 'nadie@example.test'):
            response = self.client.post(reverse('verify_email_resend'), {'email': email})
            self.assertRedirects(response, reverse('verify_email_sent'), fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)  # solo la cuenta pendiente
        self.assertEqual(mail.outbox[0].to, [REGISTRATION['email']])

    @override_settings(EMAIL_VERIFICATION_LIMIT_PER_EMAIL=3)
    def test_resend_is_limited_per_email(self):
        self.register()  # 1.er envío
        for _ in range(4):
            self.client.post(reverse('verify_email_resend'), {'email': REGISTRATION['email'].upper()})
        self.assertEqual(len(mail.outbox), 3)
        self.assertFalse(VerificationEmailRequest.objects.filter(email_digest__icontains='@').exists())

    @override_settings(EMAIL_VERIFICATION_LIMIT_PER_IP=10)
    def test_resend_is_limited_per_ip(self):
        for i in range(10):
            self.client.post(reverse('verify_email_resend'), {'email': f'n{i}@example.test'})
        response = self.client.post(reverse('verify_email_resend'), {'email': 'otro@example.test'})
        self.assertEqual(response.status_code, 429)

    def test_newer_link_works_and_older_stays_valid_until_activation(self):
        self.register()
        self.client.post(reverse('verify_email_resend'), {'email': REGISTRATION['email']})
        first, second = link_in(mail.outbox[0]), link_in(mail.outbox[1])
        self.client.get(second)
        self.assertTrue(Psychologist.objects.get().is_active)
        self.assertEqual(self.client.get(first).status_code, 302)  # ya confirmada: solo avisa

    def test_token_is_redacted_from_access_logs(self):
        line = 'GET /accounts/verify/MQ/abc-123def/ HTTP/1.1'
        self.assertEqual(redact(line), 'GET /accounts/verify/MQ/[token]/ HTTP/1.1')
        self.assertEqual(redact('GET /accounts/verify/resend/ HTTP/1.1'), 'GET /accounts/verify/resend/ HTTP/1.1')

    def test_verification_pages_are_not_indexed(self):
        response = self.client.get(reverse('verify_email_resend'))
        self.assertIn('noindex', response['X-Robots-Tag'])


class ExistingAccountsMigrationTests(TestCase):
    def test_existing_accounts_are_marked_verified(self):
        from importlib import import_module

        from django.apps import apps

        user = make_psychologist()
        Psychologist.objects.filter(pk=user.pk).update(email_verified_at=None)
        pending = Psychologist.objects.create_user(
            username='p@example.test', email='p@example.test', password=PASSWORD,
            professional_license='555', is_active=False,
        )
        migration = import_module('accounts.migrations.0005_verificacion_de_correo')
        migration.mark_existing_accounts_verified(apps, None)
        user.refresh_from_db()
        pending.refresh_from_db()
        self.assertEqual(user.email_verified_at, user.date_joined)
        self.assertTrue(user.is_active)
        self.assertFalse(pending.is_active)  # la migración no activa a nadie
