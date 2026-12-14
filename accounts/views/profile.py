from datetime import timedelta

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import F, Max, Q
from django.utils import timezone

from axes.models import AccessFailureLog, AccessLog as LoginLog

from patients.models import AccessLog, Note
from django.views.generic import TemplateView, UpdateView
from django.urls import reverse_lazy
from accounts.models import Psychologist
from django.contrib import messages
from django.contrib.auth import views as auth_views

from accounts import two_factor
from accounts.forms.profile import PasswordForm, ProfileEditForm
from accounts.views.auth import ErrorSummaryMixin

class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'accounts/dashboard.html'
    RECENT_LIMIT = 6

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        now = timezone.localtime()

        patients = user.patients.active().annotate(last_note_at=Max('notes__session_date', filter=Q(notes__archived_at__isnull=True)))
        notes = Note.objects.active().filter(patient__psychologist=user, patient__archived_at__isnull=True)

        if now.hour < 12:
            greeting = 'Buenos días'
        elif now.hour < 19:
            greeting = 'Buenas tardes'
        else:
            greeting = 'Buenas noches'

        context.update({
            'greeting': greeting,
            'patient_count': patients.count(),
            'notes_this_week': notes.filter(created_at__gte=now - timedelta(days=7)).count(),
            'last_note': notes.select_related('patient').first(),
            # Pacientes con actividad más reciente primero; los nuevos sin notas, por alta.
            'recent_patients': patients.order_by(
                F('last_note_at').desc(nulls_last=True), '-created_at'
            )[:self.RECENT_LIMIT],
            'recent_notes': notes.select_related('patient')[:5],
        })
        return context

class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = 'accounts/profile.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context['patient_count'] = user.patients.active().count()
        context['note_count'] = Note.objects.active().filter(patient__psychologist=user).count()
        context['two_factor_enabled'] = two_factor.is_enabled(user)
        if context['two_factor_enabled']:
            context['recovery_codes_left'] = two_factor.remaining_recovery_codes(user)
        return context


class AccountActivityView(LoginRequiredMixin, TemplateView):
    """Actividad de la cuenta: inicios de sesión (django-axes) y últimos accesos a expedientes.
    Solo la del usuario en sesión; nunca la de otra cuenta."""
    template_name = 'accounts/account_activity.html'
    LIMIT = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        # Axes guarda el correo normalizado (USERNAME_FIELD); si el correo cambió, lo anterior no aparece.
        context['logins'] = LoginLog.objects.filter(username=user.email).order_by('-attempt_time')[:self.LIMIT]
        context['failures'] = (
            AccessFailureLog.objects.filter(username=user.email).order_by('-attempt_time')[:self.LIMIT]
        )
        context['record_accesses'] = (
            AccessLog.objects.filter(user=user, patient__psychologist=user)
            .select_related('patient', 'note')[:self.LIMIT]
        )
        return context


class ProfileEditView(LoginRequiredMixin, ErrorSummaryMixin, UpdateView):
    model = Psychologist
    form_class = ProfileEditForm
    template_name = 'accounts/profile_edit.html'
    success_url = reverse_lazy('profile')

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, 'Perfil actualizado.')
        return super().form_valid(form)


class PasswordChangeView(LoginRequiredMixin, ErrorSummaryMixin, auth_views.PasswordChangeView):
    """Mantiene la sesión abierta en este navegador y cierra las demás (Django actualiza el hash de sesión)."""
    form_class = PasswordForm
    template_name = 'accounts/password_change.html'
    success_url = reverse_lazy('profile')

    def form_valid(self, form):
        messages.success(self.request, 'Contraseña cambiada.')
        return super().form_valid(form)
