from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import CreateView, UpdateView, ListView, DetailView
from django.urls import reverse_lazy
from django.core.serializers.json import DjangoJSONEncoder
from django.forms.models import model_to_dict
import unicodedata

from django.db.models import Max

from patients.constants import MEDICAL_HISTORY_QUESTIONS
from patients.models import MedicalHistory, Patient
from patients.forms.patient import PatientForm
from patients.services.patient_form_handler import PatientFormHandler

def fold(text):
    """Minúsculas y sin acentos: 'Núñez' -> 'nunez'."""
    decomposed = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(ch for ch in decomposed if not unicodedata.combining(ch))


class PatientListView(LoginRequiredMixin, ListView):
    model = Patient
    template_name = 'patients/patient_list.html'
    context_object_name = 'patients'
    paginate_by = 24

    def get_search(self):
        return self.request.GET.get('q', '').strip()[:100]

    def get_queryset(self):
        queryset = (
            Patient.objects.filter(psychologist=self.request.user)
            .annotate(last_note_at=Max('notes__created_at'))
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
        # Distingue "aún no hay pacientes" de "la búsqueda no encontró nada".
        context['has_patients'] = (
            context['paginator'].count > 0
            or Patient.objects.filter(psychologist=self.request.user).exists()
        )
        return context

class PatientCreateView(LoginRequiredMixin, CreateView):
    model = Patient
    form_class = PatientForm
    template_name = 'patients/patient_form.html'
    success_url = reverse_lazy('patient_list')

    def form_valid(self, form):
        form.instance.psychologist = self.request.user
        response = super().form_valid(form)
        handler = PatientFormHandler(self.request, self.object)
        handler.handle_medical_history()
        handler.handle_family_members()
        return response

class PatientDetailView(LoginRequiredMixin, DetailView):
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
    ]

    def get_queryset(self):
        return (
            Patient.objects.filter(psychologist=self.request.user)
            .select_related('medical_history')
            .prefetch_related('parents', 'siblings', 'household_members')
        )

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
        notes = patient.notes.all()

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
            'notes': notes if tab == 'notas' else None,
            'note_count': notes.count(),
            'last_note': notes.first(),
            'completeness': round(done * 100 / total),
            'missing': [name for name, ok in checks if not ok],
        })
        return context

class PatientUpdateView(LoginRequiredMixin, UpdateView):
    model = Patient
    form_class = PatientForm
    template_name = 'patients/patient_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.object:
            # Convertir el historial médico a diccionario si existe
            medical_history = None
            if hasattr(self.object, 'medical_history'):
                medical_history = model_to_dict(
                    self.object.medical_history,
                    exclude=['id', 'patient']
                )

            # Preparar datos existentes
            context['existing_data'] = {
                'medical_history': medical_history,
                'parents': [
                    model_to_dict(parent, exclude=['id', 'patient']) 
                    for parent in self.object.parents.all()
                ],
                'siblings': [
                    model_to_dict(sibling, exclude=['id', 'patient']) 
                    for sibling in self.object.siblings.all()
                ],
                'household_members': [
                    model_to_dict(member, exclude=['id', 'patient']) 
                    for member in self.object.household_members.all()
                ]
            }
        return context
    
    def form_valid(self, form):
        response = super().form_valid(form)
        handler = PatientFormHandler(self.request, self.object)
        handler.handle_medical_history()
        handler.handle_family_members()
        return response

    def get_success_url(self):
        return reverse_lazy('patient_detail', kwargs={'pk': self.object.pk})