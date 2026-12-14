"""Notas de sesión. Toda consulta pasa por PsychologistScopedMixin (patients/permissions.py):
una nota o paciente ajeno responde 404, igual que uno inexistente."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, TemplateView, UpdateView

from patients.forms.base import error_entries
from patients.forms.notes import NoteForm
from patients.models import AccessLog, Note
from patients.permissions import PsychologistScopedMixin
from patients.views.patient import archived_redirect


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
            if self.patient.is_archived:
                return archived_redirect(request, self.patient)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.patient = self.patient
        response = super().form_valid(form)
        messages.success(self.request, 'Nota guardada.')  # sin datos clínicos (DESIGN.md › Privacidad)
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'create'
        return context


class NoteDetailView(PsychologistScopedMixin, DetailView):
    """Lectura de una nota: también archivadas y de pacientes dados de baja (solo lectura).
    Editar y archivar solo se ofrecen si la nota y el paciente están activos."""
    model = Note
    template_name = 'patients/notes/detail.html'
    context_object_name = 'note'

    def get_queryset(self):
        return super().get_queryset().select_related('patient')

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()  # 404 antes de registrar nada si es ajena
        AccessLog.record(request, self.object.patient, AccessLog.NOTE_VIEW, note=self.object)
        return self.render_to_response(self.get_context_data(object=self.object))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        note = self.object
        context['patient'] = note.patient
        context['editable'] = not note.is_archived and not note.patient.is_archived
        context['restorable'] = note.is_archived and not note.patient.is_archived
        context['back_url'] = notes_tab_url(note.patient, archived=note.is_archived)
        return context


class NoteUpdateView(PsychologistScopedMixin, NoteFormMixin, UpdateView):
    model = Note

    def get_queryset(self):
        # Las notas de un paciente dado de baja son de solo lectura.
        return super().get_queryset().active().filter(patient__archived_at__isnull=True).select_related('patient')

    def get_object(self, queryset=None):
        note = super().get_object(queryset)
        self.patient = note.patient
        return note

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)  # 404 antes de registrar nada si es ajena
        AccessLog.record(request, self.patient, AccessLog.NOTE_VIEW, note=self.object, detail='Editor')
        return response

    def form_valid(self, form):
        response = super().form_valid(form)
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
        return get_object_or_404(self.get_queryset().active().filter(patient__archived_at__isnull=True),
                                 pk=self.kwargs['pk'])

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


class NoteRestoreView(PsychologistScopedMixin, View):
    model = Note

    def post(self, request, pk):
        note = get_object_or_404(self.get_queryset().archived().filter(patient__archived_at__isnull=True), pk=pk)
        note.archived_at = None
        note.save(update_fields=['archived_at'])  # no cuenta como edición
        messages.success(request, 'Nota restaurada.')
        return redirect(notes_tab_url(note.patient))
