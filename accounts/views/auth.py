from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView

from accounts.forms.auth import LoginForm, PsychologistRegistrationForm
from accounts.legal import record_acceptance
from accounts.models import Psychologist
from patients.forms.base import error_entries


class ErrorSummaryMixin:
    """Pasa los errores del formulario al resumen de errores (includes/error_summary.html)."""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = context.get('form')
        context['error_list'] = error_entries(form) if form is not None and form.is_bound else []
        return context


class LoginView(ErrorSummaryMixin, auth_views.LoginView):
    template_name = 'accounts/login.html'
    form_class = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        """Con la verificación en dos pasos activa, la contraseña solo lleva a pedir el código."""
        from accounts import two_factor
        from accounts.views.two_factor import start_two_factor_login

        user = form.get_user()
        if two_factor.is_enabled(user):
            start_two_factor_login(self.request, user, self.get_redirect_url())
            return redirect('login_verify')
        return super().form_valid(form)


class LogoutView(auth_views.LogoutView):
    """Solo POST (el botón del sidebar es un formulario): un enlace o una imagen no pueden cerrar la sesión."""
    next_page = reverse_lazy('login')

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.info(request, 'Cerraste sesión.')
        return response


class RegisterView(ErrorSummaryMixin, CreateView):
    model = Psychologist
    form_class = PsychologistRegistrationForm
    template_name = 'accounts/register.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('dashboard')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        """La cuenta queda inactiva hasta abrir el enlace del correo (accounts/verification.py)."""
        from accounts.views.verification import request_verification_email

        user = form.save(commit=False)
        user.is_active = False
        user.save()
        record_acceptance(self.request, user)  # versión, fecha e IP
        if not request_verification_email(self.request, user.email, user):
            return render(self.request, 'accounts/verify_email_limited.html', status=429)
        return redirect('verify_email_sent')
