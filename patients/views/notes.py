"""Notas de sesión. Toda consulta pasa por PsychologistScopedMixin (patients/permissions.py):
una nota o paciente ajeno responde 404, igual que uno inexistente."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, TemplateView, UpdateView

from patients.forms.base import error_entries
from patients.forms.notes import NoteForm
from patients.models import Note
from patients.permissions import PsychologistScopedMixin
from patients.services.word_cloud_service import refresh_word_cloud


def notes_tab_url(patient, archived=False):
    url = reverse('patient_detail', kwargs={'pk': patient.pk}) + '?seccion=notas'
    return url + '&archivadas=1' if archived else url


class NoteListView(PsychologistScopedMixin, View):
    """La lista de notas vive en la pestaña Notas del expediente; esta URL solo redirige."""

    def get(self, request, pk):
        return redirect(notes_tab_url(self.get_patient()))


class NoteFormMixin:
    form_class = NoteForm
    template_name = 'patients/notes/form.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = context['form']
        context['patient'] = self.patient
        context['error_list'] = error_entries(form) if form.is_bound else []
        return context

    def get_success_url(self):
        return notes_tab_url(self.patient)


class NoteCreateView(PsychologistScopedMixin, NoteFormMixin, CreateView):
    model = Note

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.patient = self.get_patient()
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.patient = self.patient
        response = super().form_valid(form)
        refresh_word_cloud(self.patient)
        messages.success(self.request, 'Nota guardada.')  # sin datos clínicos (DESIGN.md › Privacidad)
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'create'
        return context


class NoteUpdateView(PsychologistScopedMixin, NoteFormMixin, UpdateView):
    model = Note

    def get_queryset(self):
        return super().get_queryset().active().select_related('patient')

    def get_object(self, queryset=None):
        note = super().get_object(queryset)
        self.patient = note.patient
        return note

    def form_valid(self, form):
        response = super().form_valid(form)
        refresh_word_cloud(self.patient)
        messages.success(self.request, 'Cambios guardados.')
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'edit'
        context['revisions'] = self.object.history.count()
        return context


class NoteArchiveView(PsychologistScopedMixin, TemplateView):
    """confirm-dialog como página: funciona sin JavaScript y el foco empieza en "Cancelar"."""
    model = Note
    template_name = 'patients/notes/archive.html'

    def get_note(self):
        return get_object_or_404(self.get_queryset().active(), pk=self.kwargs['pk'])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['note'] = self.get_note()
        context['patient'] = context['note'].patient
        return context

    def post(self, request, *args, **kwargs):
        note = self.get_note()
        note.archived_at = timezone.now()
        note.save(update_fields=['archived_at'])  # no cuenta como edición
        refresh_word_cloud(note.patient)
        messages.success(request, 'Nota archivada. Puedes consultarla en las notas archivadas.')
        return redirect(notes_tab_url(note.patient))


class NoteRestoreView(PsychologistScopedMixin, View):
    model = Note

    def post(self, request, pk):
        note = get_object_or_404(self.get_queryset().archived(), pk=pk)
        note.archived_at = None
        note.save(update_fields=['archived_at'])  # no cuenta como edición
        refresh_word_cloud(note.patient)
        messages.success(request, 'Nota restaurada.')
        return redirect(notes_tab_url(note.patient))
