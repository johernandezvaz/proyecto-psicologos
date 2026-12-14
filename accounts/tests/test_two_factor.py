"""Verificación en dos pasos: enrolamiento, login en dos pasos, códigos de recuperación, Axes y avisos."""
import time

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts import two_factor
from accounts.models import RecoveryCode
from patients.tests.factories import PASSWORD, make_psychologist

AXES = ['axes.backends.AxesStandaloneBackend', 'django.contrib.auth.backends.ModelBackend']


def current_code(device, offset=0):
    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    totp.time = time.time() + offset
    return f'{totp.token():06d}'


def enable_for(user):
    device = TOTPDevice.objects.create(user=user, name='app', confirmed=False)
    return device, two_factor.enable(device)


class SetupTests(TestCase):
    def setUp(self):
        self.user = make_psychologist()
        self.client.force_login(self.user)

    def test_profile_shows_prominent_call_to_action(self):
        response = self.client.get(reverse('profile'))
        self.assertContains(response, 'Verificación en dos pasos')
        self.assertContains(response, reverse('two_factor_setup'))
        self.assertContains(response, 'Desactivada')

    def test_setup_page_has_server_side_svg_qr_and_is_not_cached(self):
        response = self.client.get(reverse('two_factor_setup'))
        self.assertContains(response, '<svg')
        self.assertNotContains(response, 'data:image')
        self.assertNotContains(response, 'otpauth://')  # la URL va codificada en el QR, no en texto
        self.assertIn('no-store', response['Cache-Control'])
        device = TOTPDevice.objects.get(user=self.user)
        self.assertFalse(device.confirmed)
        self.client.get(reverse('two_factor_setup'))
        self.assertEqual(TOTPDevice.objects.filter(user=self.user).count(), 1)

    def test_wrong_code_does_not_enable(self):
        self.client.get(reverse('two_factor_setup'))
        response = self.client.post(reverse('two_factor_setup'), {'code': '000000'})
        self.assertContains(response, 'no es correcto')
        self.assertFalse(two_factor.is_enabled(self.user))

    def test_valid_code_enables_shows_ten_codes_and_sends_notice(self):
        self.client.get(reverse('two_factor_setup'))
        device = TOTPDevice.objects.get(user=self.user)
        response = self.client.post(reverse('two_factor_setup'), {'code': current_code(device)})
        self.assertTrue(two_factor.is_enabled(self.user))
        self.assertIn('no-store', response['Cache-Control'])
        codes = response.context['codes']
        self.assertEqual(len(codes), 10)
        self.assertEqual(len(set(codes)), 10)
        for code in codes:
            self.assertContains(response, code)
        stored = list(RecoveryCode.objects.filter(user=self.user).values_list('code_hash', flat=True))
        self.assertEqual(len(stored), 10)
        self.assertFalse(any(code.replace('-', '') in h for code in codes for h in stored))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('activaste', mail.outbox[0].subject.lower())
        self.assertIn('/accounts/password/reset/', mail.outbox[0].body)

    def test_disable_requires_password_and_sends_notice(self):
        enable_for(self.user)
        wrong = self.client.post(reverse('two_factor_disable'), {'password': 'equivocada'})
        self.assertContains(wrong, 'La contraseña no es correcta.')
        self.assertTrue(two_factor.is_enabled(self.user))
        self.client.post(reverse('two_factor_disable'), {'password': PASSWORD})
        self.assertFalse(two_factor.is_enabled(self.user))
        self.assertFalse(RecoveryCode.objects.filter(user=self.user).exists())
        self.assertIn('desactivaste', mail.outbox[-1].subject.lower())

    def test_regenerate_codes_requires_password_and_invalidates_old(self):
        _, old = enable_for(self.user)
        self.client.post(reverse('two_factor_recovery'), {'password': 'equivocada'})
        self.assertTrue(RecoveryCode.use(self.user, old[0]))
        response = self.client.post(reverse('two_factor_recovery'), {'password': PASSWORD})
        new = response.context['codes']
        self.assertFalse(RecoveryCode.use(self.user, old[1]))
        self.assertTrue(RecoveryCode.use(self.user, new[0]))


class LoginTests(TestCase):
    def setUp(self):
        self.user = make_psychologist()
        self.device, self.codes = enable_for(self.user)

    def password_step(self, **extra):
        return self.client.post(reverse('login'), {'username': self.user.email, 'password': PASSWORD}, **extra)

    def test_without_two_factor_login_is_unchanged(self):
        other = make_psychologist('sin2fa')
        response = self.client.post(reverse('login'), {'username': other.email, 'password': PASSWORD})
        self.assertRedirects(response, reverse('dashboard'))

    def test_password_alone_does_not_log_in(self):
        response = self.password_step()
        self.assertRedirects(response, reverse('login_verify'))
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertRedirects(self.client.get(reverse('dashboard')),
                             reverse('login') + '?next=' + reverse('dashboard'))

    def test_totp_code_completes_login_and_keeps_next(self):
        self.client.post(reverse('login') + '?next=/patients/',
                         {'username': self.user.email, 'password': PASSWORD, 'next': '/patients/'})
        response = self.client.post(reverse('login_verify'), {'code': current_code(self.device)})
        self.assertRedirects(response, '/patients/', fetch_redirect_response=False)
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)

    def test_code_cannot_be_reused(self):
        code = current_code(self.device)
        self.password_step()
        self.client.post(reverse('login_verify'), {'code': code})
        self.client.logout()
        self.password_step()
        response = self.client.post(reverse('login_verify'), {'code': code})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_recovery_code_works_once(self):
        self.password_step()
        response = self.client.post(reverse('login_verify'), {'code': self.codes[0].lower()}, follow=True)
        self.assertContains(response, 'te quedan 9')
        self.client.logout()
        self.password_step()
        self.client.post(reverse('login_verify'), {'code': self.codes[0]})
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_recovery_code_of_other_user_is_rejected(self):
        other = make_psychologist('otra')
        _, other_codes = enable_for(other)
        self.password_step()
        self.client.post(reverse('login_verify'), {'code': other_codes[0]})
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_verify_without_password_step_goes_back_to_login(self):
        self.assertRedirects(self.client.get(reverse('login_verify')), reverse('login'))

    def test_pending_login_expires(self):
        self.password_step()
        session = self.client.session
        session['two_factor_pending']['started'] -= 301
        session.save()
        self.assertRedirects(self.client.post(reverse('login_verify'), {'code': current_code(self.device)}),
                             reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    @override_settings(AUTHENTICATION_BACKENDS=AXES, TRUSTED_PROXY_COUNT=0)
    def test_wrong_codes_count_in_axes_and_lock_out(self):
        self.password_step()
        for _ in range(4):
            response = self.client.post(reverse('login_verify'), {'code': '12345678901234567'})
            self.assertEqual(response.status_code, 200)
        response = self.client.post(reverse('login_verify'), {'code': '12345678901234567'})
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, 'demasiados intentos', status_code=429)
        # Bloqueado: ni la contraseña ni un código válido sirven durante el enfriamiento.
        self.assertEqual(self.password_step().status_code, 429)
        self.assertNotIn('_auth_user_id', self.client.session)

    @override_settings(AUTHENTICATION_BACKENDS=AXES, TRUSTED_PROXY_COUNT=0)
    def test_full_login_with_axes_backend(self):
        self.assertRedirects(self.password_step(), reverse('login_verify'))
        response = self.client.post(reverse('login_verify'), {'code': current_code(self.device)})
        self.assertRedirects(response, reverse('dashboard'))


@override_settings(AUTHENTICATION_BACKENDS=AXES, TRUSTED_PROXY_COUNT=0)
class ReauthLockoutTests(TestCase):
    def test_repeated_wrong_password_on_disable_logs_out(self):
        user = make_psychologist()
        enable_for(user)
        self.client.force_login(user, backend='django.contrib.auth.backends.ModelBackend')
        for _ in range(4):
            self.client.post(reverse('two_factor_disable'), {'password': 'equivocada'})
        response = self.client.post(reverse('two_factor_disable'), {'password': 'equivocada'})
        self.assertEqual(response.status_code, 429)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertTrue(two_factor.is_enabled(user))


@override_settings(REQUIRE_2FA=True)
class RequireTwoFactorTests(TestCase):
    """T8: con REQUIRE_2FA, sin verificación en dos pasos solo se puede enrolar o salir."""

    def setUp(self):
        self.user = make_psychologist()
        self.client.force_login(self.user)

    def test_everything_else_redirects_to_enrollment(self):
        for name in ('dashboard', 'patient_list', 'profile', 'patient_create', 'account_activity'):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertRedirects(response, reverse('two_factor_setup'), fetch_redirect_response=False)

    def test_login_lands_on_enrollment(self):
        self.client.logout()
        response = self.client.post(reverse('login'), {'username': self.user.email, 'password': PASSWORD},
                                    follow=True)
        self.assertEqual(response.redirect_chain[-1][0], reverse('two_factor_setup'))
        self.assertContains(response, 'primero activa la verificación en dos pasos')

    def test_enrollment_logout_and_keepalive_stay_open(self):
        self.assertEqual(self.client.get(reverse('two_factor_setup')).status_code, 200)
        self.assertEqual(self.client.post(reverse('session_keepalive')).status_code, 204)
        self.client.post(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_enrollment_unlocks_the_app(self):
        enable_for(self.user)
        self.assertEqual(self.client.get(reverse('patient_list')).status_code, 200)

    @override_settings(REQUIRE_2FA=False)
    def test_off_by_default(self):
        self.assertEqual(self.client.get(reverse('patient_list')).status_code, 200)
