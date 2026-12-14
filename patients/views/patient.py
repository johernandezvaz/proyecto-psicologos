import unicodedata

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Max, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views import View
from django.views.generic import CreateView, DetailView, FormView, ListView, TemplateView

from accounts.views.auth import ErrorSummaryMixin
from accounts.views.two_factor import PasswordConfirmMixin
from patients.constants import MEDICAL_HISTORY_QUESTIONS
from patients.changes import patient_changes
from patients.export import ExportError, describe_options, render_record_pdf
from patients.forms import FAMILY_GROUPS, MedicalHistoryForm, PatientArchiveForm, PatientForm
from patients.forms.base import error_entries
from patients.forms.export import ExportForm
from patients.forms.analysis import AnalysisFilterForm
from patients.forms.notes import NoteFilterForm
from patients.analysis.report import build_report
from patients.models import AccessLog, MedicalHistory, Note, Patient
from patients.permissions import PsychologistScopedMixin


def fold(text):
    """Minúsculas y sin acentos: 'Núñez' -> 'nunez'."""
    decomposed = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(ch for ch in decomposed if not unicodedata.combining(ch))


def archived_redirect(request, patient):
    """Un expediente dado de baja es de solo lectura hasta restaurarlo."""
    messages.info(request, 'Este paciente está dado de baja. Restáuralo para hacer cambios.')
    return redirect('patient_detail', pk=patient.pk)


class PatientListView(PsychologistScopedMixin, ListView):
    model = Patient
    template_name = 'patients/patient_list.html'
    context_object_name = 'patients'
    paginate_by = 24

    def get_search(self):
        return self.request.GET.get('q', '').strip()[:100]

    def show_archived(self):
        return self.request.GET.get('archivados') == '1'

    def get_queryset(self):
        base = super().get_queryset()
        queryset = (
            (base.archived() if self.show_archived() else base.active())
            .annotate(last_note_at=Max('notes__session_date', filter=Q(notes__archived_at__isnull=True)))
            .order_by('last_name', 'first_name')
        )
        words = [fold(word) for word in self.get_search().split()]
        if words:
            # Sin distinguir acentos ni mayúsculas ("lopez" encuentra "López"), en cualquier
            # motor de BD. Se filtra en Python: la cartera de un psicólogo es de cientos, no millones.
            names = queryset.values_list('pk', 'first_name', 'last_name')
            matches = [
                pk for pk, first, last in names
                if all(word in fold(f'{first} {last}') for word in words)
            ]
            queryset = queryset.filter(pk__in=matches)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search'] = self.get_search()
        context['show_archived'] = self.show_archived()
        context['archived_count'] = self.scope(Patient.objects.archived()).count()
        # Distingue "aún no hay pacientes" de "la búsqueda no encontró nada".
        context['has_patients'] = (
            context['paginator'].count > 0
            or self.scope(Patient.objects.all()).exists()
        )
        return context

class PatientCreateView(PsychologistScopedMixin, CreateView):
    """Alta mínima: datos personales y contacto. Historial y familia se completan desde el expediente."""
    model = Patient
    form_class = PatientForm
    template_name = 'patients/patient_form.html'

    def form_valid(self, form):
        form.instance.psychologist = self.request.user
        response = super().form_valid(form)
        # Sin datos del paciente en el aviso (DESIGN.md › Privacidad).
        messages.success(self.request, 'Paciente agregado. Completa su historial y familia cuando puedas.')
        return response

    def get_success_url(self):
        return reverse('patient_detail', kwargs={'pk': self.object.pk})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'create'
        context['error_list'] = error_entries(context['form']) if context['form'].is_bound else []
        return context


class PatientDetailView(PsychologistScopedMixin, DetailView):
    """Expediente con pestañas. Cada pestaña es una URL: ?seccion=datos, historial, familia, notas."""
    model = Patient
    template_name = 'patients/patient_detail.html'
    context_object_name = 'patient'
    TABS = [
        ('resumen', 'Resumen'),
        ('datos', 'Datos personales'),
        ('historial', 'Historial médico'),
        ('familia', 'Familia'),
        ('notas', 'Notas'),
        ('analisis', 'Análisis'),
        ('cambios', 'Historial de cambios'),  # "historial" ya es el historial médico
        ('accesos', 'Accesos'),
    ]
    CHANGES_PER_PAGE = 20
    ACCESS_PER_PAGE = 20
    NOTES_PER_PAGE = 10

    def get_queryset(self):
        return (
            super().get_queryset()
            .select_related('medical_history')
            .prefetch_related('parents', 'siblings', 'household_members')
        )

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()  # 404 antes de registrar nada si es ajeno
        # Se registra antes de armar el contexto: la pestaña Accesos ya incluye esta apertura.
        action = AccessLog.ANALYSIS_VIEW if request.GET.get('seccion') == 'analisis' else AccessLog.VIEW
        AccessLog.record(request, self.object, action)
        return self.render_to_response(self.get_context_data(object=self.object))

    def post(self, request, *args, **kwargs):
        """Solo la búsqueda de la pestaña Notas usa POST (el texto no va en la URL)."""
        if request.GET.get('seccion') != 'notas':
            return redirect(request.get_full_path())
        return self.get(request, *args, **kwargs)

    def filter_notes(self, notes):
        """Aplica los filtros de la pestaña Notas. Devuelve (notas, formulario)."""
        if self.request.method == 'POST':
            form = NoteFilterForm(self.request.POST)
        else:
            # Sin texto, las fechas pueden ir en la URL (no son contenido clínico).
            form = NoteFilterForm({key: self.request.GET.get(key, '') for key in ('desde', 'hasta')})
        if not form.is_valid():
            return notes, form
        data = form.cleaned_data
        if data['desde']:
            notes = notes.filter(session_date__gte=data['desde'])
        if data['hasta']:
            notes = notes.filter(session_date__lte=data['hasta'])
        words = [fold(word) for word in data['q'].split()]
        if words:
            # Sin acentos ni mayúsculas en cualquier motor; las notas de un paciente son cientos.
            matches = [pk for pk, content in notes.values_list('pk', 'content')
                       if all(word in fold(content) for word in words)]
            notes = notes.filter(pk__in=matches)
        return notes, form

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        patient = self.object
        tab = self.request.GET.get('seccion', 'resumen')
        if tab not in dict(self.TABS):
            tab = 'resumen'

        # Sin historial, el acceso lanza RelatedObjectDoesNotExist (subclase de AttributeError).
        medical_history = getattr(patient, 'medical_history', None)
        medical_answers = []
        if medical_history:
            for question in MEDICAL_HISTORY_QUESTIONS:
                value = getattr(medical_history, question['id'], '')
                medical_answers.append({
                    'text': question['text'],
                    'value': value,
                    'label': dict(MedicalHistory.CONDITION_CHOICES).get(value, 'Sin respuesta'),
                })

        parents = list(patient.parents.all())
        siblings = list(patient.siblings.all())
        household = list(patient.household_members.all())
        notes = patient.notes.active()
        show_archived = tab == 'notas' and self.request.GET.get('archivadas') == '1'

        # Completitud: invita a completar el expediente, nunca bloquea.
        checks = [
            ('datos de contacto', bool(patient.phone and patient.address)),
            ('historial médico', medical_history is not None),
            ('familia', bool(parents or siblings or household)),
        ]
        done = sum(1 for _, ok in checks if ok) + 1  # +1: datos básicos, obligatorios al dar de alta
        total = len(checks) + 1

        context.update({
            'tabs': self.TABS,
            'tab': tab,
            'medical_history': medical_history,
            'medical_answers': medical_answers,
            'current_conditions': [a for a in medical_answers if a['value'] == 'A'],
            'parents': parents,
            'siblings': siblings,
            'household': household,
            'family_count': len(parents) + len(siblings) + len(household),
            'show_archived': show_archived,
            'archived_count': patient.notes.archived().count() if tab == 'notas' else 0,
            'note_count': notes.count(),
            'last_note': notes.first(),
            'completeness': round(done * 100 / total),
            'missing': [name for name, ok in checks if not ok],
        })
        if tab == 'notas':
            listed, filter_form = self.filter_notes(patient.notes.archived() if show_archived else notes)
            paginator = Paginator(listed, self.NOTES_PER_PAGE)
            page = paginator.get_page(self.request.POST.get('pagina') or self.request.GET.get('pagina'))
            context.update({
                'notes_page': page,
                'notes': page.object_list,
                'filter_form': filter_form,
                'filter_errors': error_entries(filter_form) if filter_form.errors else [],
                'filtering': filter_form.is_valid() and filter_form.has_filters(),
                'searching_text': self.request.method == 'POST' and bool(filter_form.data.get('q', '').strip()),
            })
        if tab == 'analisis':
            # Controles por GET: rango, fechas, archivadas y vista. Ninguno lleva texto clínico.
            filter_form = AnalysisFilterForm(self.request.GET)
            options = filter_form.cleaned_data if filter_form.is_valid() else {
                'rango': '10', 'vista': 'palabras', 'archivadas': False, 'desde': None, 'hasta': None}
            context.update({
                'analysis': build_report(patient, self.request.user, options),
                'analysis_form': filter_form,
                'analysis_errors': error_entries(filter_form) if filter_form.errors else [],
                'analysis_query': self.request.GET,
            })
        if tab == 'cambios':
            # El paciente ya viene filtrado por psicólogo (get_queryset): su historial también.
            paginator = Paginator(patient_changes(patient), self.CHANGES_PER_PAGE)
            context['changes_page'] = paginator.get_page(self.request.GET.get('pagina'))
        if tab == 'accesos':
            # La bitácora del paciente: el paciente ya viene filtrado por psicólogo (404 si es ajeno).
            accesses = AccessLog.objects.filter(patient=patient).select_related('note')
            paginator = Paginator(accesses, self.ACCESS_PER_PAGE)
            context['access_page'] = paginator.get_page(self.request.GET.get('pagina'))
        return context

class PatientUpdateView(PsychologistScopedMixin, View):
    """Edición por secciones: ?seccion=datos (por defecto), historial o familia.
    Cada sección se guarda por separado; nada se borra y recrea en bloque."""
    template_name = 'patients/patient_form.html'
    SECTIONS = {
        'datos': ('Datos personales', 'datos'),
        'historial': ('Historial médico', 'historial'),
        'familia': ('Familia', 'familia'),
    }

    def get_section(self):
        section = self.request.GET.get('seccion', 'datos')
        return section if section in self.SECTIONS else 'datos'

    def build(self, patient, section, data=None, files=None):
        if section == 'historial':
            instance = getattr(patient, 'medical_history', None)
            return {'form': MedicalHistoryForm(data, instance=instance)}
        if section == 'familia':
            return {'formsets': [
                {'prefix': prefix, 'title': title, 'add_label': add_label,
                 'formset': formset_class(data, instance=patient, prefix=prefix)}
                for prefix, formset_class, title, add_label in FAMILY_GROUPS
            ]}
        return {'form': PatientForm(data, files, instance=patient)}

    def render_page(self, patient, section, parts):
        error_list = []
        if 'form' in parts and parts['form'].is_bound:
            error_list = error_entries(parts['form'])
        for group in parts.get('formsets', []):
            formset = group['formset']
            if formset.is_bound:
                error_list += [{'id': None, 'label': '', 'message': e} for e in formset.non_form_errors()]
                for index, form in enumerate(formset.forms, start=1):
                    error_list += error_entries(form, f"{group['title']} {index}")
        context = {
            'error_list': error_list,
            'mode': 'edit',
            'patient': patient,
            'section': section,
            'section_title': self.SECTIONS[section][0],
            'sections': [(key, label) for key, (label, _) in self.SECTIONS.items()],
            'medical_questions': MEDICAL_HISTORY_QUESTIONS,
            **parts,
        }
        return render(self.request, self.template_name, context)

    def get(self, request, *args, **kwargs):
        patient = self.get_patient()
        if patient.is_archived:
            return archived_redirect(request, patient)
        section = self.get_section()
        AccessLog.record(request, patient, AccessLog.EDIT_VIEW, detail=self.SECTIONS[section][0])
        return self.render_page(patient, section, self.build(patient, section))

    def post(self, request, *args, **kwargs):
        patient = self.get_patient()
        if patient.is_archived:
            return archived_redirect(request, patient)
        section = self.get_section()
        parts = self.build(patient, section, request.POST, request.FILES)

        if section == 'familia':
            formsets = [group['formset'] for group in parts['formsets']]
            if all(formset.is_valid() for formset in formsets):
                with transaction.atomic():
                    for formset in formsets:
                        formset.save()
                return self.success(patient, section)
        else:
            form = parts['form']
            if form.is_valid():
                if section == 'historial':
                    if form.instance.pk or form.has_answers():
                        history = form.save(commit=False)
                        history.patient = patient
                        history.save()
                else:
                    form.save()
                return self.success(patient, section)

        return self.render_page(patient, section, parts)

    def success(self, patient, section):
        messages.success(self.request, 'Cambios guardados.')
        url = reverse('patient_detail', kwargs={'pk': patient.pk})
        return redirect(f'{url}?seccion={self.SECTIONS[section][1]}')


class PatientArchiveView(PsychologistScopedMixin, FormView):
    """Dar de baja: confirm-dialog como página (funciona sin JavaScript, foco inicial en "Cancelar").
    Archiva, nunca borra: el expediente se conserva completo (NOM-004)."""
    form_class = PatientArchiveForm
    template_name = 'patients/patient_archive.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.patient = self.get_patient()
            if self.patient.is_archived:
                return redirect('patient_detail', pk=self.patient.pk)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['patient'] = self.patient
        return context

    def form_valid(self, form):
        self.patient.archived_at = timezone.now()
        self.patient.archive_reason = form.cleaned_data['reason']
        self.patient._change_reason = 'Baja'
        self.patient.save(update_fields=['archived_at', 'archive_reason'])
        messages.success(self.request, 'Paciente dado de baja. Su expediente se conserva en «Ver archivados».')
        return redirect('patient_list')


class PatientHistoryImageView(PsychologistScopedMixin, TemplateView):
    """Una versión de la foto del paciente o de la imagen de una nota, tomada del historial de cambios.

    Mismo aislamiento que el expediente (404 si el paciente es ajeno o la versión no es suya) y cada
    vista queda en la bitácora. La URL firmada caduca como cualquier otra imagen."""
    template_name = 'patients/history_image.html'
    KINDS = {
        'foto': (Patient, 'photo', 'Foto del paciente'),
        'nota': (Note, 'image', 'Imagen de la nota'),
    }

    def get(self, request, pk, kind, history_id):
        if kind not in self.KINDS:
            raise Http404
        patient = self.get_patient(pk)
        model, field_name, title = self.KINDS[kind]
        owner = {'id': patient.pk} if model is Patient else {'patient_id': patient.pk}
        version = get_object_or_404(model.history.model, history_id=history_id, **owner)
        name = getattr(version, field_name)
        if not name:
            raise Http404
        if model is Patient:
            AccessLog.record(request, patient, AccessLog.VIEW, detail='Foto del historial de cambios')
        else:
            AccessLog.record(request, patient, AccessLog.NOTE_VIEW, note=Note(pk=version.id),
                             detail='Imagen del historial de cambios')
        storage = model._meta.get_field(field_name).storage
        context = self.get_context_data(
            patient=patient, title=title, version=version, image_url=storage.url(name),
            session_date=getattr(version, 'session_date', None),
        )
        return self.render_to_response(context)


class PatientRestoreView(PsychologistScopedMixin, View):
    def post(self, request, pk):
        patient = get_object_or_404(self.scope(Patient.objects.archived()), pk=pk)
        patient.archived_at = None
        patient.archive_reason = ''
        patient._change_reason = 'Restauración'
        patient.save(update_fields=['archived_at', 'archive_reason'])
        messages.success(request, 'Paciente restaurado.')
        return redirect('patient_detail', pk=patient.pk)


@method_decorator(never_cache, name='dispatch')
class PatientExportView(PsychologistScopedMixin, ErrorSummaryMixin, PasswordConfirmMixin, FormView):
    """Exportar el expediente a PDF y responderlo directamente, sin guardarlo en ningún lado.

    Pide la contraseña (los fallos cuentan en Axes). Tras confirmarla, durante REAUTH_SECONDS el
    mismo usuario puede exportar de nuevo, este u otro expediente, sin volver a escribirla."""
    form_class = ExportForm
    template_name = 'patients/patient_export.html'
    REAUTH_SESSION_KEY = 'export_reauth'
    REAUTH_SECONDS = 5 * 60

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.patient = self.get_patient()
        return super().dispatch(request, *args, **kwargs)

    def recently_reauthenticated(self):
        data = self.request.session.get(self.REAUTH_SESSION_KEY) or {}
        if data.get('user') != self.request.user.pk:
            return False
        return 0 <= timezone.now().timestamp() - data.get('at', 0) < self.REAUTH_SECONDS

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'require_password': not self.recently_reauthenticated()}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['patient'] = self.patient
        return context

    def form_valid(self, form):
        if form.asked_password:
            self.request.session[self.REAUTH_SESSION_KEY] = {
                'user': self.request.user.pk, 'at': timezone.now().timestamp(),
            }
        options = {
            'include_archived': form.cleaned_data['include_archived'],
            'include_images': form.cleaned_data['include_images'],
        }
        try:
            pdf = render_record_pdf(self.patient, self.request.user, **options)
        except ExportError:
            form.add_error(None, 'No se pudo generar el PDF. Inténtalo de nuevo en unos minutos.')
            return self.form_invalid(form)
        AccessLog.record(self.request, self.patient, AccessLog.EXPORT, detail=describe_options(**options))
        response = HttpResponse(pdf, content_type='application/pdf')
        filename = f'expediente-{self.patient.pk}-{timezone.localdate():%Y%m%d}.pdf'
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
