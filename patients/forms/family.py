"""Familiares como formsets: cada uno se agrega, edita o quita por separado
(DESIGN.md › family-member-row). Sustituye a las listas paralelas name[] del formulario viejo."""

from django import forms
from django.forms import inlineformset_factory
from django.utils import timezone

from patients.forms.base import AccessibleFormMixin, DateInput
from patients.models import HouseholdMember, Parent, Patient, Sibling


class FamilyMemberForm(AccessibleFormMixin, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'birth_date' in self.fields:
            self.fields['birth_date'].widget.attrs['max'] = timezone.localdate().isoformat()
            self.fields['birth_date'].help_text = 'Opcional. Déjala vacía si no se conoce.'

    def clean_birth_date(self):
        value = self.cleaned_data.get('birth_date')
        if value and value > timezone.localdate():
            raise forms.ValidationError('La fecha no puede ser futura.')
        return value


class ParentForm(FamilyMemberForm):
    class Meta:
        model = Parent
        fields = ['name', 'birth_date', 'education_level', 'occupation', 'pathological_history']
        labels = {
            'name': 'Nombre completo',
            'birth_date': 'Fecha de nacimiento',
            'education_level': 'Escolaridad',
            'occupation': 'Ocupación',
            'pathological_history': 'Antecedentes patológicos',
        }
        widgets = {'birth_date': DateInput(), 'pathological_history': forms.Textarea(attrs={'rows': 2})}


class SiblingForm(FamilyMemberForm):
    class Meta:
        model = Sibling
        fields = ['name', 'birth_date', 'education_level', 'has_addictions', 'pathological_history']
        labels = {
            'name': 'Nombre completo',
            'birth_date': 'Fecha de nacimiento',
            'education_level': 'Escolaridad',
            'has_addictions': 'Tiene adicciones',
            'pathological_history': 'Antecedentes patológicos',
        }
        widgets = {'birth_date': DateInput(), 'pathological_history': forms.Textarea(attrs={'rows': 2})}


class HouseholdMemberForm(FamilyMemberForm):
    class Meta:
        model = HouseholdMember
        fields = ['name', 'relationship', 'medical_history']
        labels = {
            'name': 'Nombre completo',
            'relationship': 'Parentesco',
            'medical_history': 'Antecedentes médicos',
        }
        help_texts = {'relationship': 'Por ejemplo: abuela materna, padrastro.'}
        widgets = {'medical_history': forms.Textarea(attrs={'rows': 2})}


def _formset(model, form):
    # extra=1: el servidor siempre manda una fila vacía para agregar un familiar sin JavaScript.
    # Si se deja vacía, el formset la ignora (no cambió). Con JavaScript se oculta y se usa «Agregar».
    return inlineformset_factory(Patient, model, form=form, extra=1, can_delete=True)


ParentFormSet = _formset(Parent, ParentForm)
SiblingFormSet = _formset(Sibling, SiblingForm)
HouseholdFormSet = _formset(HouseholdMember, HouseholdMemberForm)

# (prefijo, formset, título, texto del botón)
FAMILY_GROUPS = [
    ('parents', ParentFormSet, 'Padres o tutores', 'Agregar padre, madre o tutor'),
    ('siblings', SiblingFormSet, 'Hermanos', 'Agregar hermano o hermana'),
    ('household', HouseholdFormSet, 'Viven en el hogar', 'Agregar persona que vive en el hogar'),
]
