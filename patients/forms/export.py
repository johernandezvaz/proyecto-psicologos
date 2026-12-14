from django import forms

from accounts.forms.two_factor import PasswordConfirmForm


class ExportForm(PasswordConfirmForm):
    """Opciones del PDF y, si la reautenticación ya caducó, la contraseña (los fallos cuentan en Axes)."""
    include_archived = forms.BooleanField(
        label='Incluir notas archivadas', required=False,
        help_text='Aparecen al final de su fecha, marcadas como «Archivada».',
    )
    include_images = forms.BooleanField(
        label='Incluir imágenes', required=False,
        help_text='La foto del paciente y las imágenes adjuntas a las notas. El archivo pesará más.',
    )
    field_order = ['include_archived', 'include_images', 'password']

    def __init__(self, *args, require_password=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not require_password:
            del self.fields['password']

    @property
    def asked_password(self):
        return 'password' in self.fields
