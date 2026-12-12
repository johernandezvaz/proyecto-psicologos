"""Recuperación de contraseña: el flujo estándar de Django con límite de envíos.

- Misma página exista o no la cuenta (y aunque ese correo ya haya agotado sus envíos).
- Máximo PASSWORD_RESET_LIMIT_PER_EMAIL solicitudes por correo y PASSWORD_RESET_LIMIT_PER_IP por IP
  cada hora; pasado el de IP se responde 429 con un aviso genérico.
- El enlace es de un solo uso y caduca en PASSWORD_RESET_TIMEOUT. Al cambiar la contraseña,
  todas las sesiones abiertas dejan de valer (Django verifica el hash de la contraseña en cada petición).
"""
from axes.utils import reset as axes_reset
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse_lazy

from accounts.forms.profile import NewPasswordForm, ResetRequestForm
from accounts.models import PasswordResetRequest
from accounts.security import client_ip
from accounts.views.auth import ErrorSummaryMixin


class PasswordResetView(ErrorSummaryMixin, auth_views.PasswordResetView):
    form_class = ResetRequestForm
    template_name = 'accounts/password_reset.html'
    success_url = reverse_lazy('password_reset_done')

    def form_valid(self, form):
        ip = client_ip(self.request)
        if PasswordResetRequest.ip_over_limit(ip):
            return render(self.request, 'accounts/password_reset_limited.html', status=429)
        if not PasswordResetRequest.register(form.cleaned_data['email'], ip):
            return HttpResponseRedirect(self.get_success_url())  # sin enviar, misma respuesta
        return super().form_valid(form)


class PasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = 'accounts/password_reset_done.html'


class PasswordResetConfirmView(ErrorSummaryMixin, auth_views.PasswordResetConfirmView):
    form_class = NewPasswordForm
    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('password_reset_complete')
    post_reset_login = False

    def form_valid(self, form):
        response = super().form_valid(form)
        # Si la cuenta estaba bloqueada por intentos fallidos, la contraseña nueva la desbloquea.
        axes_reset(username=form.user.email)
        return response


class PasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    """Sin página propia: vuelve al login con el aviso."""

    def get(self, request, *args, **kwargs):
        messages.success(request, 'Contraseña actualizada. Cerramos las sesiones abiertas en otros dispositivos; ya puedes iniciar sesión.')
        return HttpResponseRedirect(reverse_lazy('login'))
