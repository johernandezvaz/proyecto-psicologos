"""T10 y T11: historial sin contraseñas, límite de intentos de login y sesión por inactividad."""
from django.conf import settings
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import RequestFactory, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from accounts.models import Psychologist
from accounts.security import LOCKOUT_MESSAGE, client_ip
from patients.tests.factories import PASSWORD, make_psychologist

WITH_AXES = override_settings(AUTHENTICATION_BACKENDS=[
    'axes.backends.AxesStandaloneBackend', 'django.contrib.auth.backends.ModelBackend',
], TRUSTED_PROXY_COUNT=0)


class HistoryWithoutPasswordTests(TestCase):
    def test_history_does_not_store_password_or_last_login(self):
        fields = {f.name for f in Psychologist.history.model._meta.get_fields()}
        self.assertNotIn('password', fields)
        self.assertNotIn('last_login', fields)

    def test_login_does_not_create_a_revision(self):
        user = make_psychologist()
        revisions = user.history.count()
        self.client.post(reverse('login'), {'username': user.email, 'password': PASSWORD})
        user.refresh_from_db()
        self.assertIsNotNone(user.last_login)
        self.assertEqual(user.history.count(), revisions)

    def test_password_change_keeps_no_hash_in_history(self):
        user = make_psychologist()
        user.set_password('Otra-clave-segura-2026')
        user.save()
        self.assertFalse(hasattr(user.history.first(), 'password'))


class HistoryMigrationTests(TransactionTestCase):
    """La migración vacía los hashes que ya estaban guardados antes de quitar las columnas."""

    def test_existing_hashes_are_cleared(self):
        executor = MigrationExecutor(connection)
        before, after = [('accounts', '0001_initial')], [('accounts', '0002_historial_sin_contrasena')]
        executor.migrate(before)
        old_apps = executor.loader.project_state(before).apps
        Historical = old_apps.get_model('accounts', 'HistoricalPsychologist')
        Historical.objects.create(
            id=1, email='a@example.test', username='a@example.test', password='pbkdf2_sha256$hash',
            professional_license='1', history_date='2026-01-01T00:00:00Z', history_type='+',
            is_superuser=False, is_staff=False, is_active=True, date_joined='2026-01-01T00:00:00Z',
            first_name='', last_name='', institution='', updated_at='2026-01-01T00:00:00Z',
        )

        from importlib import import_module
        migration = import_module('accounts.migrations.0002_historial_sin_contrasena')
        migration.clear_password_hashes(old_apps, None)
        self.assertEqual(Historical.objects.get().password, '')

        executor.loader.build_graph()
        executor.migrate(after)
        with connection.cursor() as cursor:
            columns = {c.name for c in connection.introspection.get_table_description(
                cursor, 'accounts_historicalpsychologist')}
        self.assertNotIn('password', columns)
        self.assertNotIn('last_login', columns)


@WITH_AXES
class LoginRateLimitTests(TestCase):
    def setUp(self):
        self.user = make_psychologist()

    def fail(self, email, ip='198.51.100.1'):
        return self.client.post(reverse('login'), {'username': email, 'password': 'incorrecta'}, REMOTE_ADDR=ip)

    def test_locks_an_email_after_five_failures_from_any_ip(self):
        for n in range(5):
            self.fail(self.user.email.upper() if n % 2 else self.user.email, ip=f'198.51.100.{n + 10}')
        response = self.client.post(reverse('login'), {'username': self.user.email, 'password': PASSWORD},
                                    REMOTE_ADDR='203.0.113.99')
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, LOCKOUT_MESSAGE, status_code=429)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_locks_an_ip_after_five_failures_with_any_email(self):
        for n in range(5):
            self.fail(f'nadie{n}@example.test')
        response = self.client.post(reverse('login'), {'username': self.user.email, 'password': PASSWORD},
                                    REMOTE_ADDR='198.51.100.1')
        self.assertEqual(response.status_code, 429)

    def test_lockout_message_is_the_same_for_unknown_emails(self):
        for _ in range(5):
            self.fail('no-existe@example.test')
        unknown = self.fail('no-existe@example.test', ip='203.0.113.50')
        for _ in range(5):
            self.fail(self.user.email, ip='203.0.113.60')
        known = self.fail(self.user.email, ip='203.0.113.70')
        self.assertEqual(unknown.status_code, known.status_code)
        self.assertContains(unknown, LOCKOUT_MESSAGE, status_code=429)
        self.assertContains(known, LOCKOUT_MESSAGE, status_code=429)
        self.assertNotContains(known, 'no son correctos', status_code=429)

    def test_fewer_failures_still_allow_login(self):
        for _ in range(4):
            self.fail(self.user.email)
        response = self.client.post(reverse('login'), {'username': self.user.email, 'password': PASSWORD},
                                    REMOTE_ADDR='198.51.100.1')
        self.assertRedirects(response, reverse('dashboard'), fetch_redirect_response=False)


class ClientIpTests(TestCase):
    def ip(self, proxies, forwarded, remote='10.0.0.1'):
        request = RequestFactory().get('/', HTTP_X_FORWARDED_FOR=forwarded, REMOTE_ADDR=remote)
        with self.settings(TRUSTED_PROXY_COUNT=proxies):
            return client_ip(request)

    def test_spoofed_left_entries_are_ignored(self):
        self.assertEqual(self.ip(1, '6.6.6.6, 203.0.113.5'), '203.0.113.5')
        self.assertEqual(self.ip(2, '6.6.6.6, 203.0.113.5, 10.1.1.1'), '203.0.113.5')

    def test_without_proxies_uses_remote_addr(self):
        self.assertEqual(self.ip(0, '6.6.6.6'), '10.0.0.1')


class SessionTimeoutTests(TestCase):
    def setUp(self):
        self.user = make_psychologist()
        self.client.login(username=self.user.email, password=PASSWORD)

    def test_session_expires_after_30_minutes_of_inactivity(self):
        self.assertEqual(settings.SESSION_COOKIE_AGE, 1800)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
        self.assertEqual(self.client.session.get_expiry_age(), 1800)

    def test_every_page_has_the_timeout_dialog(self):
        response = self.client.get(reverse('dashboard'))
        self.assertContains(response, 'data-session-dialog')
        self.assertContains(response, 'data-session-seconds="1800"')
        self.assertContains(response, 'js/session-timeout.js')

    def test_keepalive_renews_the_session(self):
        response = self.client.post(reverse('session_keepalive'))
        self.assertEqual(response.status_code, 204)
        self.assertIn('sessionid', response.cookies)  # cookie reenviada con nueva caducidad

    def test_keepalive_without_session_is_401(self):
        self.client.logout()
        self.assertEqual(self.client.post(reverse('session_keepalive')).status_code, 401)

    def test_login_explains_inactivity_logout(self):
        self.client.logout()
        self.assertContains(self.client.get(reverse('login') + '?inactividad=1'), '30 minutos sin actividad')


@WITH_AXES
class LoginActivityTests(TestCase):
    """Los inicios de sesión exitosos y fallidos quedan para «Actividad de la cuenta»."""

    def test_failed_and_successful_logins_appear_in_account_activity(self):
        user = make_psychologist()
        self.client.post(reverse('login'), {'username': user.email.upper(), 'password': 'equivocada'})
        self.client.post(reverse('login'), {'username': user.email, 'password': PASSWORD})
        response = self.client.get(reverse('account_activity'))
        self.assertEqual(len(response.context['failures']), 1)
        self.assertEqual(len(response.context['logins']), 1)
