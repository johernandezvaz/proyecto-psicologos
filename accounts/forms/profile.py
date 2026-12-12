from django import forms
from django.conf import settings
from django.contrib.auth.forms import PasswordChangeForm, PasswordResetForm, SetPasswordForm
from django.urls import reverse

from accounts.forms.auth import INVALID_EMAIL, PASSWORD_HELP, normalize_email
from accounts.mail import send_mail_template_later
from accounts.models import Psychologist
from patients.forms.base import AccessibleFormMixin


class ProfileEditForm(AccessibleFormMixin, forms.ModelForm):
    class Meta:
        model = Psychologist
        fields = ['first_name', 'last_name', 'email', 'institution']
        labels = {
            'first_name': 'Nombre(s)',
            'last_name': 'Apellidos',
            'email': 'Correo electrónico',
            'institution': 'Institución o consultorio',
        }
        help_texts = {
            'email': 'Es con el que inicias sesión.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('first_name', 'last_name', 'email'):
            self.fields[name].required = True
        self.fields['first_name'].widget.attrs['autocomplete'] = 'given-name'
        self.fields['last_name'].widget.attrs['autocomplete'] = 'family-name'
        self.fields['email'].widget.attrs['autocomplete'] = 'email'
        self.fields['email'].error_messages['invalid'] = INVALID_EMAIL
        self.fields['institution'].widget.attrs['autocomplete'] = 'organization'

    def clean_email(self):
        email = normalize_email(self.cleaned_data.get('email'))
        taken = Psychologist.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists()
        if taken:
            raise forms.ValidationError('Ya hay otra cuenta con este correo.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = user.email  # username sigue al correo (antes conservaba el anterior)
        if commit:
            user.save()
        return user


class PasswordForm(AccessibleFormMixin, PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].label = 'Contraseña actual'
        self.fields['new_password1'].label = 'Contraseña nueva'
        self.fields['new_password1'].help_text = PASSWORD_HELP
        self.fields['new_password2'].label = 'Confirma la contraseña nueva'
        self.fields['new_password2'].help_text = ''
        self.error_messages['password_incorrect'] = 'La contraseña actual no es correcta.'



class ResetRequestForm(AccessibleFormMixin, PasswordResetForm):
    """Pide el enlace. Django solo envía si hay una cuenta activa con ese correo; la página
    siguiente es la misma en ambos casos."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields['email']
        field.label = 'Correo electrónico'
        field.error_messages['invalid'] = INVALID_EMAIL
        field.widget.attrs.update({'autocomplete': 'email', 'inputmode': 'email', 'autofocus': True})

    def clean_email(self):
        return normalize_email(self.cleaned_data.get('email'))

    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email,
                  html_email_template_name=None):
        path = reverse('password_reset_confirm', kwargs={'uidb64': context['uid'], 'token': context['token']})
        send_mail_template_later('password_reset', to_email, {
            'first_name': context['user'].first_name,
            'reset_url': f"{context['protocol']}://{context['domain']}{path}",
            'valid_minutes': settings.PASSWORD_RESET_TIMEOUT // 60,
        })


class NewPasswordForm(AccessibleFormMixin, SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['new_password1'].label = 'Contraseña nueva'
        self.fields['new_password1'].help_text = PASSWORD_HELP
        self.fields['new_password1'].widget.attrs['autocomplete'] = 'new-password'
        self.fields['new_password2'].label = 'Confirma la contraseña nueva'
        self.fields['new_password2'].help_text = ''
        self.fields['new_password2'].widget.attrs['autocomplete'] = 'new-password'
