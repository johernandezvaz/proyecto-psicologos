from django import forms

from patients.constants import MEDICAL_HISTORY_QUESTIONS
from patients.forms.base import AccessibleFormMixin
from patients.models import MedicalHistory


class MedicalHistoryForm(AccessibleFormMixin, forms.ModelForm):
    """Las 9 preguntas con escala Nunca / Pasado / Presente. Se puede guardar a medias."""

    class Meta:
        model = MedicalHistory
        fields = [question['id'] for question in MEDICAL_HISTORY_QUESTIONS]
        widgets = {question['id']: forms.RadioSelect for question in MEDICAL_HISTORY_QUESTIONS}
        labels = {question['id']: question['text'] for question in MEDICAL_HISTORY_QUESTIONS}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.choices = MedicalHistory.CONDITION_CHOICES  # sin la opción vacía "---------"
            field.required = False

    def has_answers(self):
        return any(self.cleaned_data.get(name) for name in self.fields)
