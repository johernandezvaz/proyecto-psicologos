from datetime import timedelta

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import F, Max, Q
from django.utils import timezone

from patients.models import Note
from django.views.generic import TemplateView, UpdateView
from django.urls import reverse_lazy
from accounts.models import Psychologist
from accounts.forms.profile import ProfileEditForm

class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'accounts/dashboard.html'
    RECENT_LIMIT = 6

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        now = timezone.localtime()

        patients = user.patients.annotate(last_note_at=Max('notes__session_date', filter=Q(notes__archived_at__isnull=True)))
        notes = Note.objects.active().filter(patient__psychologist=user)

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

class ProfileEditView(LoginRequiredMixin, UpdateView):
    model = Psychologist
    form_class = ProfileEditForm
    template_name = 'accounts/profile_edit.html'
    success_url = reverse_lazy('profile')

    def get_object(self):
        return self.request.user