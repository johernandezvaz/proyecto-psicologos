"""T6: aviso de privacidad y términos (borrador), aceptación al registrarse y al cambiar de versión."""
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.legal import LEGAL_VERSION
from accounts.models import LegalAcceptance, Psychologist
from accounts.tests.test_two_factor import enable_for
from patients.tests.factories import PASSWORD, make_psychologist

NEW_VERSION = mock.patch('accounts.legal.LEGAL_VERSION', '2099-01-01')


class LegalPagesTests(TestCase):
    def test_pages_are_public_and_indexable_without_a_draft_banner(self):
        for name in ('privacy', 'terms'):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertNotIn('X-Robots-Tag', response.headers)
                self.assertNotContains(response, 'Pendiente de revisión legal')
                self.assertNotContains(response, 'legal-draft')
                self.assertNotContains(response, 'COMPLETAR')  # lo que falta está en docs/MISSING_COMPLIANCE.md
                self.assertContains(response, LEGAL_VERSION)

    def test_privacy_lists_the_real_processors_and_arco_rights(self):
        response = self.client.get(reverse('privacy'))
        for text in ('Render', 'Oregón', 'Cloudinary', 'PostgreSQL', 'Resend', 'Google (Chrome)',
                     'Microsoft (Edge)', 'ARCO', 'NOM-004'):
            self.assertContains(response, text)

    def test_footer_and_register_link_to_both(self):
        for page in (reverse('landing'), reverse('register')):
            response = self.client.get(page)
            self.assertContains(response, reverse('privacy'))
            self.assertContains(response, reverse('terms'))


@override_settings(TRUSTED_PROXY_COUNT=0)
class RegistrationAcceptanceTests(TestCase):
    DATA = {
        'first_name': 'Ana', 'last_name': 'Ruiz', 'email': 'ana@example.test',
        'professional_license': '7654321', 'password1': PASSWORD, 'password2': PASSWORD,
    }

    def test_checkbox_is_required(self):
        response = self.client.post(reverse('register'), self.DATA)
        self.assertContains(response, 'acepta el aviso de privacidad y los términos')
        self.assertFalse(Psychologist.objects.exists())

    def test_acceptance_stores_version_date_and_ip(self):
        self.client.post(reverse('register'), {**self.DATA, 'accept_legal': 'on'}, REMOTE_ADDR='198.51.100.4')
        acceptance = LegalAcceptance.objects.get()
        self.assertEqual(acceptance.user.email, 'ana@example.test')
        self.assertEqual(acceptance.version, LEGAL_VERSION)
        self.assertEqual(acceptance.ip_address, '198.51.100.4')
        self.assertIsNotNone(acceptance.accepted_at)


class NewVersionTests(TestCase):
    def setUp(self):
        self.user = make_psychologist()
        self.client.force_login(self.user)

    def test_current_version_lets_the_user_in(self):
        self.assertEqual(self.client.get(reverse('patient_list')).status_code, 200)

    def test_new_version_must_be_accepted_before_anything_else(self):
        with NEW_VERSION:
            response = self.client.get(reverse('patient_list'))
            self.assertRedirects(response, reverse('legal_accept') + '?next=%2Fpatients%2F',
                                 fetch_redirect_response=False)
            page = self.client.get(response['Location'])
            self.assertContains(page, 'Actualizamos el aviso de privacidad')
            self.assertEqual(self.client.get(reverse('privacy')).status_code, 200)
            refused = self.client.post(reverse('legal_accept'), {'next': '/patients/'})
            self.assertContains(refused, 'acepta el aviso de privacidad')
            accepted = self.client.post(reverse('legal_accept'), {'accept': 'on', 'next': '/patients/'})
            self.assertRedirects(accepted, '/patients/', fetch_redirect_response=False)
            self.assertEqual(self.client.get(reverse('patient_list')).status_code, 200)
        self.assertEqual(list(self.user.legal_acceptances.values_list('version', flat=True)),
                         ['2099-01-01', LEGAL_VERSION])

    def test_login_with_old_version_goes_to_accept(self):
        self.client.logout()
        with NEW_VERSION:
            response = self.client.post(reverse('login'), {'username': self.user.email, 'password': PASSWORD},
                                        follow=True)
        self.assertEqual(response.redirect_chain[-1][0].split('?')[0], reverse('legal_accept'))

    def test_next_cannot_leave_the_site(self):
        with NEW_VERSION:
            response = self.client.post(reverse('legal_accept'), {'accept': 'on', 'next': 'https://evil.example/'})
        self.assertRedirects(response, reverse('dashboard'), fetch_redirect_response=False)

    @override_settings(REQUIRE_2FA=True)
    def test_works_together_with_required_two_factor(self):
        with NEW_VERSION:
            first = self.client.get(reverse('dashboard'))
            self.assertTrue(first['Location'].startswith(reverse('legal_accept')))
            self.assertEqual(self.client.get(first['Location']).status_code, 200)
            self.client.post(reverse('legal_accept'), {'accept': 'on'})
            second = self.client.get(reverse('dashboard'))
            self.assertRedirects(second, reverse('two_factor_setup'), fetch_redirect_response=False)
            enable_for(self.user)
            self.assertEqual(self.client.get(reverse('dashboard')).status_code, 200)
