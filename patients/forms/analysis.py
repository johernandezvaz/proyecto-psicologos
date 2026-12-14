from django import forms

from patients.analysis.text import normalize_term, tokenize
from patients.forms.base import AccessibleFormMixin, DateInput
from patients.models import Theme

MAX_THEME_TERMS = 30


class ThemeForm(AccessibleFormMixin, forms.ModelForm):
    class Meta:
        model = Theme
        fields = ['name', 'terms', 'color']
        widgets = {'terms': forms.Textarea(attrs={'rows': 5})}
        help_texts = {
            'terms': 'Uno por línea o separados por comas, de una o dos palabras. '
                     'Da igual el tiempo verbal o los acentos: «duerme» cuenta como «dormir».',
        }

    def __init__(self, *args, psychologist, **kwargs):
        super().__init__(*args, **kwargs)
        self.psychologist = psychologist

    def clean_name(self):
        name = ' '.join(self.cleaned_data['name'].split())
        others = Theme.objects.filter(psychologist=self.psychologist, name__iexact=name)
        if self.instance.pk:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise forms.ValidationError('Ya tienes un tema con ese nombre.')
        return name

    def clean_terms(self):
        theme = Theme(terms=self.cleaned_data['terms'])
        terms = theme.term_list()
        if not terms:
            raise forms.ValidationError('Escribe al menos un término.')
        if len(terms) > MAX_THEME_TERMS:
            raise forms.ValidationError(f'Usa como máximo {MAX_THEME_TERMS} términos por tema.')
        too_long = [term for term in terms if len(tokenize(term)) > 2]
        if too_long:
            raise forms.ValidationError('Cada término debe tener una o dos palabras.')
        if not any(normalize_term(term) for term in terms):
            raise forms.ValidationError('Los términos deben tener letras.')
        return '\n'.join(terms)


RANGE_CHOICES = [('5', 'Últimas 5 sesiones'), ('10', 'Últimas 10 sesiones'), ('todas', 'Todas las sesiones'),
                 ('fechas', 'Entre fechas')]
VIEW_CHOICES = [('palabras', 'Palabras'), ('temas', 'Mis temas')]


class AnalysisFilterForm(AccessibleFormMixin, forms.Form):
    """Controles de la pestaña Análisis. Van por GET: ninguno lleva texto clínico."""
    rango = forms.ChoiceField(label='Sesiones', choices=RANGE_CHOICES, initial='10', required=False)
    desde = forms.DateField(label='Desde', required=False, widget=DateInput())
    hasta = forms.DateField(label='Hasta', required=False, widget=DateInput())
    archivadas = forms.BooleanField(label='Incluir notas archivadas', required=False)
    vista = forms.ChoiceField(label='Ver por', choices=VIEW_CHOICES, initial='palabras', required=False,
                              widget=forms.RadioSelect)

    def __init__(self, data=None, **kwargs):
        data = data.copy() if data is not None else {}
        data.setdefault('rango', '10')
        data.setdefault('vista', 'palabras')
        super().__init__(data, **kwargs)

    def clean(self):
        cleaned = super().clean()
        cleaned['rango'] = cleaned.get('rango') or '10'
        cleaned['vista'] = cleaned.get('vista') or 'palabras'
        desde, hasta = cleaned.get('desde'), cleaned.get('hasta')
        if desde or hasta:
            cleaned['rango'] = 'fechas'  # escribir una fecha basta para filtrar por fechas
        elif cleaned['rango'] == 'fechas':
            self.add_error('desde', 'Elige al menos una fecha, o cambia «Sesiones» a otra opción.')
        if desde and hasta and desde > hasta:
            self.add_error('hasta', '«Hasta» debe ser igual o posterior a «Desde».')
        return cleaned
