from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from accounts.models import Psychologist
from patients.forms.base import AccessibleFormMixin

INVALID_EMAIL = 'Escribe un correo válido, por ejemplo nombre@dominio.com.'
PASSWORD_HELP = 'Mínimo 8 caracteres. Que no sea solo números ni se parezca a tu nombre o correo.'


def normalize_email(value):
    return (value or '').strip().lower()


UNVERIFIED_MESSAGE = ('Tu cuenta aún no está activa: abre el enlace que te enviamos por correo. '
                      'Si no lo encuentras o ya caducó, pide uno nuevo.')


class LoginForm(AccessibleFormMixin, AuthenticationForm):
    """Inicio de sesión con correo, sin distinguir mayúsculas."""

    error_messages = {
        'invalid_login': 'El correo o la contraseña no son correctos.',
        'inactive': 'Esta cuenta está desactivada.',
    }

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields['username'].label = 'Correo electrónico'
        self.fields['username'].widget = forms.EmailInput(attrs={
            'class': 'form-input', 'autocomplete': 'username', 'autofocus': True, 'inputmode': 'email',
        })
        self.fields['password'].label = 'Contraseña'

    def clean(self):
        try:
            return super().clean()
        except forms.ValidationError:
            # Contraseña correcta de una cuenta que aún no confirma su correo: se le dice qué hacer.
            # Solo quien conoce la contraseña llega a ver este aviso.
            from accounts.verification import needs_verification

            email, password = self.cleaned_data.get('username'), self.cleaned_data.get('password')
            user = get_user_model().objects.filter(email__iexact=email or '').first()
            if needs_verification(user) and password and user.check_password(password):
                raise forms.ValidationError(UNVERIFIED_MESSAGE, code='unverified') from None
            raise

    def clean_username(self):
        # Cuentas creadas antes de normalizar el correo pueden tener mayúsculas: se busca sin distinguirlas.
        email = normalize_email(self.cleaned_data.get('username'))
        user = get_user_model().objects.filter(email__iexact=email).only('email').first()
        return user.email if user else email


class PsychologistRegistrationForm(AccessibleFormMixin, UserCreationForm):
    accept_legal = forms.BooleanField(
        label='Acepto el aviso de privacidad y los términos',
        error_messages={'required': 'Para crear la cuenta, acepta el aviso de privacidad y los términos.'},
    )

    class Meta:
        model = Psychologist
        fields = ['first_name', 'last_name', 'email', 'professional_license', 'institution']
        labels = {
            'first_name': 'Nombre(s)',
            'last_name': 'Apellidos',
            'email': 'Correo electrónico',
            'professional_license': 'Cédula profesional',
            'institution': 'Institución o consultorio',
        }
        help_texts = {
            'professional_license': 'Aparece en tu menú lateral junto a tu nombre.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('first_name', 'last_name', 'email', 'professional_license'):
            self.fields[name].required = True
        self.fields['first_name'].widget.attrs['autocomplete'] = 'given-name'
        self.fields['last_name'].widget.attrs['autocomplete'] = 'family-name'
        self.fields['email'].widget.attrs.update({'autocomplete': 'email', 'inputmode': 'email'})
        self.fields['email'].error_messages['invalid'] = INVALID_EMAIL
        self.fields['institution'].widget.attrs['autocomplete'] = 'organization'
        self.fields['password1'].label = 'Contraseña'
        self.fields['password1'].help_text = PASSWORD_HELP
        self.fields['password2'].label = 'Confirma la contraseña'
        self.fields['password2'].help_text = ''

    def clean_email(self):
        email = normalize_email(self.cleaned_data.get('email'))
        if Psychologist.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Ya hay una cuenta con este correo. Inicia sesión o usa otro correo.')
        return email

    def clean_professional_license(self):
        license_number = self.cleaned_data.get('professional_license', '').strip()
        if Psychologist.objects.filter(professional_license__iexact=license_number).exists():
            raise forms.ValidationError('Esta cédula ya está registrada en otra cuenta.')
        return license_number

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = user.email
        if commit:
            user.save()
        return user


class ResendVerificationForm(AccessibleFormMixin, forms.Form):
    email = forms.EmailField(label='Correo electrónico', max_length=254)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields['email']
        field.error_messages['invalid'] = INVALID_EMAIL
        field.widget.attrs.update({'autocomplete': 'email', 'inputmode': 'email', 'autofocus': True})

    def clean_email(self):
        return normalize_email(self.cleaned_data.get('email'))
