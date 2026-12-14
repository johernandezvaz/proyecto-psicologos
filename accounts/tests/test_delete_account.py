from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase

from accounts.models import LegalAcceptance, Psychologist
from patients.models import Patient
from patients.tests.factories import make_psychologist, make_record


def run(*args):
    out = StringIO()
    call_command('delete_account', *args, stdout=out)
    return out.getvalue()


class DeleteAccountCommandTests(TestCase):
    def test_dry_run_by_default(self):
        user = make_psychologist()
        output = run(user.email.upper())
        self.assertIn('Simulación', output)
        self.assertTrue(Psychologist.objects.filter(pk=user.pk).exists())

    def test_confirm_deletes_account_and_its_own_rows(self):
        user = make_psychologist()
        output = run(user.email, '--confirm')
        self.assertIn('Cuenta borrada', output)
        self.assertFalse(Psychologist.objects.filter(pk=user.pk).exists())
        self.assertFalse(LegalAcceptance.objects.filter(user_id=user.pk).exists())

    def test_refuses_accounts_with_patients(self):
        user = make_psychologist()
        make_record(user)
        with self.assertRaisesMessage(CommandError, 'nada clínico se borra'):
            run(user.email, '--confirm')
        self.assertTrue(Patient.objects.filter(psychologist=user).exists())

    def test_refuses_superusers_and_unknown_emails(self):
        admin = Psychologist.objects.create_superuser(username='root@example.test', email='root@example.test',
                                                      password='x-Clave-larga-123')
        with self.assertRaisesMessage(CommandError, 'superusuario'):
            run(admin.email, '--confirm')
        with self.assertRaisesMessage(CommandError, 'No hay ninguna cuenta'):
            run('nadie@example.test')
