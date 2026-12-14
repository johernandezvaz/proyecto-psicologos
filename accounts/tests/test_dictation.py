"""U10: el consentimiento del dictado se guarda en la cuenta, no en el navegador."""
from django.test import TestCase
from django.urls import reverse

from patients.tests.factories import make_psychologist, make_record


class DictationConsentTests(TestCase):
    def setUp(self):
        self.user = make_psychologist()
        self.client.force_login(self.user)
        self.patient = make_record(self.user)['patient']
        self.editor = reverse('note_create', args=[self.patient.pk])

    def test_editor_knows_whether_the_account_consented(self):
        page = self.client.get(self.editor)
        self.assertContains(page, f'data-dictation-consent-url="{reverse("dictation_consent")}"')
        self.assertNotContains(page, 'data-dictation-consented')
        self.assertEqual(self.client.post(reverse('dictation_consent')).status_code, 204)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.dictation_consent_at)
        self.assertContains(self.client.get(self.editor), 'data-dictation-consented')

    def test_consent_is_kept_and_recorded_in_history(self):
        self.client.post(reverse('dictation_consent'))
        self.user.refresh_from_db()
        first = self.user.dictation_consent_at
        self.client.post(reverse('dictation_consent'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.dictation_consent_at, first)
        self.assertTrue(self.user.history.filter(dictation_consent_at=first).exists())

    def test_profile_can_revoke_it(self):
        self.client.post(reverse('dictation_consent'))
        self.assertContains(self.client.get(reverse('profile')), 'Retirar consentimiento')
        response = self.client.post(reverse('dictation_consent'), {'action': 'revoke'})
        self.assertRedirects(response, reverse('profile'), fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.dictation_consent_at)
        self.assertNotContains(self.client.get(self.editor), 'data-dictation-consented')

    def test_requires_login_and_post(self):
        self.assertEqual(self.client.get(reverse('dictation_consent')).status_code, 405)
        self.client.logout()
        response = self.client.post(reverse('dictation_consent'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response['Location'])
