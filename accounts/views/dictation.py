"""Consentimiento del dictado por voz, guardado en la cuenta (Psychologist.dictation_consent_at).

- El editor de notas lo da con fetch al aceptar el aviso (204).
- El perfil lo retira con un formulario normal (redirige con mensaje).
"""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View


class DictationConsentView(LoginRequiredMixin, View):
    http_method_names = ['post']

    def post(self, request):
        user = request.user
        if request.POST.get('action') == 'revoke':
            user.dictation_consent_at = None
            user.save(update_fields=['dictation_consent_at', 'updated_at'])
            messages.success(request, 'Retiraste el consentimiento del dictado. Se te pedirá de nuevo si lo usas.')
            return redirect('profile')
        if user.dictation_consent_at is None:
            user.dictation_consent_at = timezone.now()
            user.save(update_fields=['dictation_consent_at', 'updated_at'])
        return HttpResponse(status=204)
