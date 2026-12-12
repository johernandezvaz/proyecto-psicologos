
from django import forms
from django.utils import timezone

from patients.forms.base import AccessibleFormMixin, DateInput
from patients.images import sanitize_image
from patients.models import Patient

MAX_PHOTO_MB = 5


class PatientForm(AccessibleFormMixin, forms.ModelForm):
    """Datos personales y de contacto. Obligatorios: nombre, apellidos, nacimiento y género."""

    remove_photo = forms.BooleanField(required=False, label='Quitar foto')

    class Meta:
        model = Patient
        fields = [
            'photo', 'first_name', 'last_name', 'birth_date', 'gender',
            'phone', 'email', 'address',
            'birthplace', 'education_level', 'marital_status', 'religion', 'voluntary_assistance',
        ]
        labels = {
            'photo': 'Foto',
            'first_name': 'Nombre(s)',
            'last_name': 'Apellidos',
            'birth_date': 'Fecha de nacimiento',
            'gender': 'Género',
            'phone': 'Teléfono',
            'email': 'Correo electrónico',
            'address': 'Dirección',
            'birthplace': 'Lugar de nacimiento',
            'education_level': 'Escolaridad',
            'marital_status': 'Estado civil',
            'religion': 'Religión',
            'voluntary_assistance': 'Acude por voluntad propia',
        }
        help_texts = {
            'phone': 'Del paciente o, si es menor, de su tutor.',
            'education_level': 'Por ejemplo: 3.º de primaria.',
        }
        widgets = {
            'photo': forms.FileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
            'birth_date': DateInput(),
            'phone': forms.TextInput(attrs={'inputmode': 'tel'}),
            'address': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['gender'].choices = [('', 'Selecciona…')] + Patient.GENDER_CHOICES
        self.fields['marital_status'].choices = [('', 'Sin especificar')] + Patient.MARITAL_STATUS_CHOICES
        self.fields['birth_date'].widget.attrs['max'] = timezone.localdate().isoformat()

    def clean_birth_date(self):
        value = self.cleaned_data['birth_date']
        today = timezone.localdate()
        if value > today:
            raise forms.ValidationError('La fecha de nacimiento no puede ser futura.')
        if today.year - value.year > 120:
            raise forms.ValidationError('Revisa el año: el paciente tendría más de 120 años.')
        return value

    def clean_photo(self):
        photo = self.cleaned_data.get('photo')
        if photo and getattr(photo, 'size', 0) > MAX_PHOTO_MB * 1024 * 1024:
            raise forms.ValidationError(f'La foto pesa más de {MAX_PHOTO_MB} MB. Usa una imagen más ligera.')
        return sanitize_image(photo) if photo else photo

    def save(self, commit=True):
        patient = super().save(commit=False)
        if self.cleaned_data.get('remove_photo') and not self.files.get(self.add_prefix('photo')):
            patient.photo = None
        if commit:
            patient.save()
        return patient


class PatientArchiveForm(AccessibleFormMixin, forms.Form):
    reason = forms.CharField(
        label='Motivo de la baja', required=False, max_length=300,
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Por ejemplo: alta terapéutica, cambio de ciudad, abandono del tratamiento.',
    )
