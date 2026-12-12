from django import forms

from accounts import two_factor
from accounts.security import LOCKOUT_MESSAGE, is_locked_out, record_failure
from patients.forms.base import AccessibleFormMixin


class CodeForm(AccessibleFormMixin, forms.Form):
    """Código de 6 dígitos de la app (o uno de recuperación, si se permite)."""
    code = forms.CharField(label='Código de verificación', max_length=32, strip=True)

    def __init__(self, *args, allow_recovery=False, **kwargs):
        super().__init__(*args, **kwargs)
        widget = self.fields['code'].widget
        widget.attrs.update({'autocomplete': 'one-time-code', 'autofocus': True, 'spellcheck': 'false',
                             'autocapitalize': 'characters'})
        if allow_recovery:
            self.fields['code'].help_text = ('Los 6 dígitos que muestra tu app de autenticación, '
                                             'o uno de tus códigos de recuperación.')
        else:
            widget.attrs['inputmode'] = 'numeric'
            self.fields['code'].help_text = 'Los 6 dígitos que muestra tu app de autenticación.'
        self.fields['code'].error_messages['required'] = 'Escribe el código.'


class PasswordConfirmForm(AccessibleFormMixin, forms.Form):
    """Pide la contraseña para una acción sensible. Los fallos cuentan en Axes como un login fallido."""
    password = forms.CharField(label='Tu contraseña', strip=False, widget=forms.PasswordInput)

    def __init__(self, *args, user, request, **kwargs):
        self.user = user
        self.request = request
        self.locked_out = False
        super().__init__(*args, **kwargs)
        self.fields['password'].widget.attrs['autocomplete'] = 'current-password'
        self.fields['password'].error_messages['required'] = 'Escribe tu contraseña.'

    def clean_password(self):
        password = self.cleaned_data['password']
        if is_locked_out(self.request, self.user.email):
            self.locked_out = True
            raise forms.ValidationError(LOCKOUT_MESSAGE)
        if not self.user.check_password(password):
            self.locked_out = record_failure(self.request, self.user.email)
            raise forms.ValidationError(LOCKOUT_MESSAGE if self.locked_out else 'La contraseña no es correcta.')
        return password


def remaining_codes_message(user):
    remaining = two_factor.remaining_recovery_codes(user)
    if remaining == 0:
        return 'Usaste tu último código de recuperación. Genera códigos nuevos desde tu perfil.'
    return f'Usaste un código de recuperación; te quedan {remaining}. Puedes generar nuevos desde tu perfil.'
