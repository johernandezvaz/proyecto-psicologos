from django import forms


class AccessibleFormMixin:
    """Estilo y accesibilidad comunes (DESIGN.md › Forms).

    - Clase .form-input en los campos de texto y selects.
    - autocomplete="off" en datos clínicos (no deben quedar en el autocompletado del navegador).
    - Los campos con error apuntan a su mensaje con aria-describedby
      (Django 5 ya pone aria-invalid y enlaza el texto de ayuda).
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if not isinstance(widget, (forms.CheckboxInput, forms.RadioSelect, forms.FileInput)):
                widget.attrs.setdefault('class', 'form-input')
            widget.attrs.setdefault('autocomplete', 'off')

    def full_clean(self):
        super().full_clean()
        for name in self.errors:
            if name not in self.fields:
                continue
            bound = self[name]
            ids = [f'{bound.auto_id}_error']
            if self.fields[name].help_text:
                ids.append(f'{bound.auto_id}_helptext')
            self.fields[name].widget.attrs['aria-describedby'] = ' '.join(ids)


def error_entries(form, group_label=None):
    """Errores de un form como [{'id', 'label', 'message'}] para el resumen de errores."""
    entries = [{'id': None, 'label': '', 'message': error} for error in form.non_field_errors()]
    prefix = f'{group_label} · ' if group_label else ''
    for name, errors in form.errors.items():
        if name not in form.fields:
            continue
        bound = form[name]
        for error in errors:
            entries.append({'id': bound.id_for_label, 'label': prefix + str(bound.label), 'message': error})
    return entries


class DateInput(forms.DateInput):
    """<input type="date"> con el formato ISO que el navegador necesita para precargar el valor."""
    input_type = 'date'

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format='%Y-%m-%d')
