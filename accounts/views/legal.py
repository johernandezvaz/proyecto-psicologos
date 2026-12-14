"""Aviso de privacidad y términos (páginas públicas e indexables) y la pantalla para aceptar una
versión nueva (ver accounts/legal.py)."""
from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import FormView, TemplateView

from accounts.legal import LEGAL_VERSION, has_accepted_current, record_acceptance
from accounts.views.auth import ErrorSummaryMixin
from patients.forms.base import AccessibleFormMixin

ACCEPT_REQUIRED = 'Para continuar, acepta el aviso de privacidad y los términos.'


class LegalPageMixin:
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['legal_version'] = LEGAL_VERSION
        return context


class PrivacyView(LegalPageMixin, TemplateView):
    template_name = 'legal/privacy.html'


class TermsView(LegalPageMixin, TemplateView):
    template_name = 'legal/terms.html'


class AcceptForm(AccessibleFormMixin, forms.Form):
    accept = forms.BooleanField(label='Acepto el aviso de privacidad y los términos',
                                error_messages={'required': ACCEPT_REQUIRED})


class LegalAcceptView(LoginRequiredMixin, ErrorSummaryMixin, LegalPageMixin, FormView):
    form_class = AcceptForm
    template_name = 'legal/accept.html'

    def get_next(self):
        target = self.request.POST.get('next') or self.request.GET.get('next') or ''
        if url_has_allowed_host_and_scheme(target, {self.request.get_host()},
                                           require_https=self.request.is_secure()):
            return target
        return ''

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and has_accepted_current(request):
            return redirect(self.get_next() or 'dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['next'] = self.get_next()
        context['first_time'] = not self.request.user.legal_acceptances.exists()
        return context

    def form_valid(self, form):
        record_acceptance(self.request, self.request.user)
        messages.success(self.request, 'Gracias. Registramos tu aceptación.')
        return redirect(self.get_next() or 'dashboard')
