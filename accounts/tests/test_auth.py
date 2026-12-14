"""Acceso: los fallos corregidos al rediseñar login y registro no deben volver."""
from django.test import TestCase
from django.urls import reverse

from accounts.models import Psychologist
from patients.tests.factories import PASSWORD, make_psychologist


class AuthTests(TestCase):
    def test_logout_requires_post(self):
        user = make_psychologist()
        self.client.login(username=user.email, password=PASSWORD)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)
        self.client.post(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_ignores_email_case(self):
        user = make_psychologist()
        response = self.client.post(reverse('login'), {'username': user.email.upper(), 'password': PASSWORD})
        self.assertRedirects(response, reverse('dashboard'), fetch_redirect_response=False)

    def test_register_normalizes_email_and_waits_for_verification(self):
        response = self.client.post(reverse('register'), {
            'first_name': 'Ana', 'last_name': 'Ruiz', 'email': 'Ana.Ruiz@Example.TEST',
            'professional_license': '7654321', 'password1': PASSWORD, 'password2': PASSWORD,
            'accept_legal': 'on',
        })
        self.assertRedirects(response, reverse('verify_email_sent'), fetch_redirect_response=False)
        user = Psychologist.objects.get()
        self.assertEqual(user.email, 'ana.ruiz@example.test')
        self.assertFalse(user.is_active)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_register_rejects_duplicate_email_in_any_case(self):
        user = make_psychologist()
        response = self.client.post(reverse('register'), {
            'first_name': 'X', 'last_name': 'Y', 'email': user.email.upper(),
            'professional_license': '1111111', 'password1': PASSWORD, 'password2': PASSWORD,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Psychologist.objects.count(), 1)
