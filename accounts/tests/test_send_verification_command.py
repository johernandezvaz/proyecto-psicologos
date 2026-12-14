from io import StringIO
from unittest import mock

from django.core import mail
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from accounts.mail import MailResult
from accounts.models import Psychologist
from patients.tests.factories import PASSWORD, make_psychologist


@override_settings(SITE_URL='https://sigmundfiles.com')
class SendVerificationCommandTests(TestCase):
    def pending(self):
        return Psychologist.objects.create_user(
            username='p@example.test', email='p@example.test', password=PASSWORD,
            professional_license='555', is_active=False)

    def run_command(self, email):
        out = StringIO()
        call_command('send_verification_email', email, stdout=out)
        return out.getvalue()

    def test_sends_link_to_pending_account_using_site_url(self):
        self.pending()
        output = self.run_command('P@Example.test')
        self.assertIn('activa=False', output)
        self.assertIn('enviado', output)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('https://sigmundfiles.com/accounts/verify/', mail.outbox[0].body)
        self.assertNotIn('/accounts/verify/', output)  # nunca imprime el enlace

    def test_active_account_gets_nothing(self):
        user = make_psychologist()
        output = self.run_command(user.email)
        self.assertIn('no está pendiente', output)
        self.assertEqual(mail.outbox, [])

    def test_unknown_email(self):
        with self.assertRaisesMessage(CommandError, 'No hay ninguna cuenta'):
            self.run_command('nadie@example.test')

    def test_shows_the_smtp_error(self):
        self.pending()
        with mock.patch('accounts.verification.send_mail_template',
                        return_value=MailResult(False, 'SMTPAuthenticationError 535: bad credentials')):
            with self.assertRaisesMessage(CommandError, 'SMTPAuthenticationError 535'):
                self.run_command('p@example.test')

    @override_settings(SITE_URL='')
    def test_refuses_without_site_url(self):
        self.pending()
        with self.assertRaisesMessage(CommandError, 'Falta SITE_URL'):
            self.run_command('p@example.test')
        self.assertEqual(mail.outbox, [])
