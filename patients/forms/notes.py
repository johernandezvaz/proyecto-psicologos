
from django import forms
from django.utils import timezone

from patients.forms.base import AccessibleFormMixin, DateInput
from patients.images import sanitize_image
from patients.models import Note

MAX_IMAGE_MB = 8


class NoteForm(AccessibleFormMixin, forms.ModelForm):
    remove_image = forms.BooleanField(required=False, label='Quitar imagen')

    class Meta:
        model = Note
        fields = ['session_date', 'duration_minutes', 'content', 'image']
        labels = {
            'session_date': 'Fecha de la sesión',
            'duration_minutes': 'Duración',
            'content': 'Nota',
            'image': 'Imagen adjunta',
        }
        help_texts = {
            'duration_minutes': 'En minutos.',
        }
        widgets = {
            'session_date': DateInput(),
            'duration_minutes': forms.NumberInput(attrs={'min': 1, 'max': 600, 'inputmode': 'numeric'}),
            'content': forms.Textarea(attrs={'rows': 16, 'spellcheck': 'true'}),
            'image': forms.FileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['session_date'].widget.attrs['max'] = timezone.localdate().isoformat()
        self.fields['content'].widget.attrs['class'] = 'form-input note-editor__text'
        self.fields['content'].error_messages['required'] = 'La nota está vacía.'

    def clean_session_date(self):
        value = self.cleaned_data['session_date']
        if value > timezone.localdate():
            raise forms.ValidationError('La fecha de la sesión no puede ser futura.')
        return value

    def clean_duration_minutes(self):
        value = self.cleaned_data.get('duration_minutes')
        if value is not None and not 1 <= value <= 600:
            raise forms.ValidationError('Escribe una duración entre 1 y 600 minutos.')
        return value

    def clean_content(self):
        value = self.cleaned_data['content'].strip()
        if not value:
            raise forms.ValidationError('La nota está vacía.')
        return value

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image and getattr(image, 'size', 0) > MAX_IMAGE_MB * 1024 * 1024:
            raise forms.ValidationError(f'La imagen pesa más de {MAX_IMAGE_MB} MB.')
        return sanitize_image(image) if image else image

    def save(self, commit=True):
        note = super().save(commit=False)
        if self.cleaned_data.get('remove_image') and not self.files.get(self.add_prefix('image')):
            note.image = None
        if commit:
            note.save()
        return note
