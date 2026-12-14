"""Análisis de patrones: «Ignorar este término» desde el expediente y Perfil › Análisis (temas e
ignorados). Todo pasa por PsychologistScopedMixin: lo ajeno responde 404.

Los mensajes nunca repiten el término ni el tema (pueden ser datos clínicos)."""
import re
from urllib.parse import urlencode

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, TemplateView, UpdateView

from accounts.views.auth import ErrorSummaryMixin
from patients.forms.analysis import AnalysisFilterForm, ThemeForm
from patients.models import IgnoredTerm, Theme
from patients.permissions import PsychologistScopedMixin

# Una clave normalizada: una o dos palabras en minúsculas y sin acentos.
TERM_KEY = re.compile(r'^[a-z]+( [a-z]+)?$')


def analysis_tab_url(patient, data=None):
    """URL de la pestaña con los mismos controles (rango, fechas, archivadas, vista)."""
    query = {'seccion': 'analisis'}
    form = AnalysisFilterForm(data)
    if data is not None and form.is_valid():
        cleaned = form.cleaned_data
        query.update({'rango': cleaned['rango'], 'vista': cleaned['vista']})
        for name in ('desde', 'hasta'):
            if cleaned.get(name):
                query[name] = cleaned[name].isoformat()
        if cleaned.get('archivadas'):
            query['archivadas'] = 'on'
    return reverse('patient_detail', kwargs={'pk': patient.pk}) + '?' + urlencode(query)


class IgnoreTermView(PsychologistScopedMixin, View):
    """POST desde el detalle de un término: deja de mostrarlo en todos los pacientes."""

    def post(self, request, pk):
        patient = self.get_patient()  # 404 si es ajeno
        key = request.POST.get('term', '')
        label = ' '.join(request.POST.get('label', '').split())[:80] or key
        if not TERM_KEY.match(key) or len(key) > 80:
            raise Http404
        IgnoredTerm.objects.get_or_create(psychologist=request.user, term=key, defaults={'label': label})
        messages.success(request, 'Término ignorado. Puedes volver a mostrarlo desde Perfil › Análisis.')
        return redirect(analysis_tab_url(patient, request.POST))


class AnalysisSettingsView(PsychologistScopedMixin, TemplateView):
    template_name = 'patients/analysis/settings.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['themes'] = self.scope(Theme.objects.all())
        context['ignored'] = self.scope(IgnoredTerm.objects.all())
        return context


class ThemeFormMixin(ErrorSummaryMixin):
    model = Theme
    form_class = ThemeForm
    template_name = 'patients/analysis/theme_form.html'
    success_url = reverse_lazy('analysis_settings')

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'psychologist': self.request.user}


class ThemeCreateView(PsychologistScopedMixin, ThemeFormMixin, CreateView):
    def form_valid(self, form):
        form.instance.psychologist = self.request.user
        messages.success(self.request, 'Tema creado.')
        return super().form_valid(form)


class ThemeUpdateView(PsychologistScopedMixin, ThemeFormMixin, UpdateView):
    def form_valid(self, form):
        messages.success(self.request, 'Tema actualizado.')
        return super().form_valid(form)


class ThemeDeleteView(PsychologistScopedMixin, TemplateView):
    """confirm-dialog como página. Un tema es una agrupación del psicólogo, no un dato clínico:
    borrarlo no toca ninguna nota."""
    model = Theme
    template_name = 'patients/analysis/theme_delete.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['theme'] = get_object_or_404(self.get_queryset(), pk=self.kwargs['pk'])
        return context

    def post(self, request, pk):
        get_object_or_404(self.get_queryset(), pk=pk).delete()
        messages.success(request, 'Tema eliminado. Tus notas no cambiaron.')
        return redirect('analysis_settings')


class IgnoredTermRestoreView(PsychologistScopedMixin, View):
    model = IgnoredTerm

    def post(self, request, pk):
        get_object_or_404(self.get_queryset(), pk=pk).delete()
        messages.success(request, 'El término vuelve a aparecer en el análisis.')
        return redirect('analysis_settings')
