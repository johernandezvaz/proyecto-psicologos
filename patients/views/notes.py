"""Notas de sesión. Toda consulta se limita a pacientes del psicólogo en sesión:
una nota o paciente ajeno responde 404, igual que uno inexistente."""
import logging

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, TemplateView, UpdateView

from patients.forms.base import error_entries
from patients.forms.notes import NoteForm
from patients.models import Note, Patient
from patients.services.word_cloud_service import WordCloudService

logger = logging.getLogger(__name__)


def notes_tab_url(patient, archived=False):
    url = reverse('patient_detail', kwargs={'pk': patient.pk}) + '?seccion=notas'
    return url + '&archivadas=1' if archived else url


class OwnNotesMixin(LoginRequiredMixin):
    def get_queryset(self):
        return Note.objects.filter(patient__psychologist=self.request.user).select_related('patient')


class NoteListView(LoginRequiredMixin, View):
    """La lista de notas vive en la pestaña Notas del expediente; esta URL solo redirige."""

    def get(self, request, pk):
        patient = get_object_or_404(Patient, pk=pk, psychologist=request.user)
        return redirect(notes_tab_url(patient))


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


class NoteCreateView(LoginRequiredMixin, NoteFormMixin, CreateView):
    model = Note

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.patient = get_object_or_404(Patient, pk=kwargs['pk'], psychologist=request.user)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.patient = self.patient
        response = super().form_valid(form)
        try:
            WordCloudService().update_word_clouds(self.patient, self.object.content)
        except Exception:  # la nube es accesoria: nunca debe impedir guardar la nota
            logger.exception('No se pudo actualizar la nube de palabras de la nota %s', self.object.pk)
        messages.success(self.request, 'Nota guardada.')  # sin datos clínicos (DESIGN.md › Privacidad)
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'create'
        return context


class NoteUpdateView(OwnNotesMixin, NoteFormMixin, UpdateView):
    model = Note

    def get_queryset(self):
        return super().get_queryset().active()

    def get_object(self, queryset=None):
        note = super().get_object(queryset)
        self.patient = note.patient
        return note

    def form_valid(self, form):
        messages.success(self.request, 'Cambios guardados.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'edit'
        context['revisions'] = self.object.history.count()
        return context


class NoteArchiveView(OwnNotesMixin, TemplateView):
    """confirm-dialog como página: funciona sin JavaScript y el foco empieza en "Cancelar"."""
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
        messages.success(request, 'Nota archivada. Puedes consultarla en las notas archivadas.')
        return redirect(notes_tab_url(note.patient))


class NoteRestoreView(OwnNotesMixin, View):
    def post(self, request, pk):
        note = get_object_or_404(self.get_queryset().archived(), pk=pk)
        note.archived_at = None
        note.save(update_fields=['archived_at'])  # no cuenta como edición
        messages.success(request, 'Nota restaurada.')
        return redirect(notes_tab_url(note.patient))
