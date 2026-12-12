"""Verificación en dos pasos: segundo paso del login, activar, desactivar y regenerar códigos.

Login con 2 pasos activos: la contraseña correcta NO inicia sesión; solo deja en la sesión anónima
quién la escribió (por TWO_FACTOR_LOGIN_TIMEOUT). Cada código incorrecto cuenta en Axes como un
login fallido, así que el límite de 5 intentos cubre contraseña y código juntos.
"""
import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.generic import FormView

from accounts import two_factor
from accounts.models import RecoveryCode
from accounts.forms.two_factor import CodeForm, PasswordConfirmForm, remaining_codes_message
from accounts.mail import send_mail_template_later
from accounts.security import is_locked_out, lockout_response, record_failure
from accounts.views.auth import ErrorSummaryMixin

PENDING_KEY = 'two_factor_pending'


def start_two_factor_login(request, user, next_url):
    request.session.cycle_key()
    request.session[PENDING_KEY] = {
        'user_id': user.pk, 'backend': user.backend, 'started': time.time(), 'next': next_url,
    }


def notify(request, kind):
    """Aviso por correo de un cambio de seguridad (sin datos clínicos)."""
    user = request.user
    send_mail_template_later(kind, user.email, {
        'first_name': user.first_name,
        'when': timezone.localtime(),
        'reset_url': request.build_absolute_uri(reverse('password_reset')),
    })


@method_decorator(never_cache, name='dispatch')
class LoginVerifyView(ErrorSummaryMixin, FormView):
    form_class = CodeForm
    template_name = 'accounts/login_verify.html'

    def dispatch(self, request, *args, **kwargs):
        pending = request.session.get(PENDING_KEY)
        expired = not pending or time.time() - pending['started'] > settings.TWO_FACTOR_LOGIN_TIMEOUT
        self.user = None if expired else get_user_model().objects.filter(pk=pending['user_id'], is_active=True).first()
        if self.user is None:
            request.session.pop(PENDING_KEY, None)
            messages.info(request, 'Vuelve a escribir tu correo y contraseña.')
            return redirect('login')
        self.pending = pending
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'allow_recovery': True}

    def locked(self):
        self.request.session.pop(PENDING_KEY, None)
        return lockout_response(self.request)

    def form_valid(self, form):
        if is_locked_out(self.request, self.user.email):
            return self.locked()
        method = two_factor.verify(self.user, form.cleaned_data['code'])
        if method is None:
            if record_failure(self.request, self.user.email):
                return self.locked()
            form.add_error('code', 'El código no es correcto o ya caducó.')
            return self.form_invalid(form)

        self.request.session.pop(PENDING_KEY, None)
        login(self.request, self.user, backend=self.pending['backend'])
        if method == 'recovery':
            messages.warning(self.request, remaining_codes_message(self.user))
        next_url = self.pending.get('next') or ''
        if not url_has_allowed_host_and_scheme(next_url, {self.request.get_host()}, self.request.is_secure()):
            next_url = reverse(settings.LOGIN_REDIRECT_URL)
        return redirect(next_url)


class PasswordConfirmMixin:
    """Formulario de contraseña; si Axes bloquea, cierra la sesión."""

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'user': self.request.user, 'request': self.request}

    def form_invalid(self, form):
        if getattr(form, 'locked_out', False):
            logout(self.request)
            return lockout_response(self.request)
        return super().form_invalid(form)


@method_decorator(never_cache, name='dispatch')
class TwoFactorSetupView(LoginRequiredMixin, ErrorSummaryMixin, FormView):
    """Muestra el QR y la clave, y activa al recibir un código válido. La página no se guarda en caché:
    contiene la clave secreta."""
    form_class = CodeForm
    template_name = 'accounts/two_factor_setup.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and two_factor.is_enabled(request.user):
            return redirect('profile')
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        device = two_factor.pending_device(self.request.user)
        context.update({'qr_svg': two_factor.qr_svg(device), 'secret': two_factor.secret_for_display(device)})
        return context

    def form_valid(self, form):
        device = two_factor.pending_device(self.request.user)
        if not device.verify_token(two_factor.clean_code(form.cleaned_data['code'])):
            form.add_error('code', 'El código no es correcto. Revisa que la hora de tu teléfono sea automática.')
            return self.form_invalid(form)
        codes = two_factor.enable(device)
        notify(self.request, 'two_factor_enabled')
        messages.success(self.request, 'Verificación en dos pasos activada.')
        return render(self.request, 'accounts/two_factor_codes.html', {'codes': codes, 'just_enabled': True})


@method_decorator(never_cache, name='dispatch')
class TwoFactorDisableView(LoginRequiredMixin, ErrorSummaryMixin, PasswordConfirmMixin, FormView):
    form_class = PasswordConfirmForm
    template_name = 'accounts/two_factor_disable.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not two_factor.is_enabled(request.user):
            return redirect('profile')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        two_factor.disable(self.request.user)
        notify(self.request, 'two_factor_disabled')
        messages.success(self.request, 'Verificación en dos pasos desactivada.')
        return redirect('profile')


@method_decorator(never_cache, name='dispatch')
class RecoveryCodesView(LoginRequiredMixin, ErrorSummaryMixin, PasswordConfirmMixin, FormView):
    """Genera códigos nuevos (los anteriores dejan de servir). Pide la contraseña."""
    form_class = PasswordConfirmForm
    template_name = 'accounts/two_factor_recovery.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not two_factor.is_enabled(request.user):
            return redirect('profile')
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['remaining'] = two_factor.remaining_recovery_codes(self.request.user)
        return context

    def form_valid(self, form):
        codes = RecoveryCode.generate_for(self.request.user)
        return render(self.request, 'accounts/two_factor_codes.html', {'codes': codes, 'just_enabled': False})
