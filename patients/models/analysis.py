"""Análisis de patrones entre sesiones: conteos por nota, temas e ignorados (ver patients/analysis)."""
from django.conf import settings
from django.db import models

from patients.models.notes import Note


class NoteTerm(models.Model):
    """Cuántas veces aparece un término (palabra o bigrama, ya lematizado) en una nota.

    Es un dato derivado del contenido: se recalcula al crear o editar la nota y cuando cambia
    ANALYZER_VERSION. No lleva historial (el historial está en la nota misma).
    """
    note = models.ForeignKey(Note, on_delete=models.CASCADE, related_name='terms')
    term = models.CharField(max_length=80)          # clave: lema sin acentos ("dormir", "su mama")
    label = models.CharField(max_length=80)         # cómo se muestra ("dormir", "su mamá")
    count = models.PositiveIntegerField()
    version = models.PositiveSmallIntegerField()    # ANALYZER_VERSION con que se calculó

    class Meta:
        constraints = [models.UniqueConstraint(fields=['note', 'term'], name='note_term_unique')]
        indexes = [models.Index(fields=['term'])]

    def __str__(self):
        return f'Término de la nota {self.note_id}'  # sin el término: puede ser clínico


class Theme(models.Model):
    """Tema del psicólogo: agrupa varios términos o sinónimos ("sueño": dormir, insomnio, pesadilla)."""
    COLORS = [
        ('navy', 'Azul marino'),
        ('teal', 'Turquesa'),
        ('amber', 'Ámbar'),
        ('green', 'Verde'),
        ('slate', 'Gris pizarra'),
    ]
    psychologist = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='themes')
    name = models.CharField('Nombre del tema', max_length=60)
    terms = models.TextField('Términos y sinónimos',
                             help_text='Uno por línea o separados por comas. Pueden ser una o dos palabras.')
    color = models.CharField('Color', max_length=10, choices=COLORS, default='navy')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['psychologist', 'name'], name='theme_name_unique')]

    def __str__(self):
        return f'Tema {self.pk}'

    def term_list(self):
        """Los términos tal como los escribió el psicólogo, sin vacíos ni repetidos."""
        seen, result = set(), []
        for raw in self.terms.replace(',', '\n').splitlines():
            value = ' '.join(raw.split())
            if value and value.casefold() not in seen:
                seen.add(value.casefold())
                result.append(value)
        return result

    def keys(self):
        """Claves normalizadas (lema sin acentos) de sus términos.

        Una misma mención cuenta una sola vez: si el tema ya tiene «mamá», el bigrama «su mamá»
        sobra (cada «su mamá» ya es un «mamá») y se descarta.
        """
        from patients.analysis.text import normalize_term

        keys = {key for key in (normalize_term(term) for term in self.term_list()) if key}
        singles = {key for key in keys if ' ' not in key}
        return {key for key in keys if ' ' not in key or not singles & set(key.split(' '))}


class IgnoredTerm(models.Model):
    """Término que un psicólogo decidió no ver en el análisis de ninguno de sus pacientes."""
    psychologist = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                     related_name='ignored_terms')
    term = models.CharField(max_length=80)      # clave normalizada
    label = models.CharField(max_length=80)     # cómo se muestra
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['label']
        constraints = [models.UniqueConstraint(fields=['psychologist', 'term'], name='ignored_term_unique')]

    def __str__(self):
        return f'Término ignorado {self.pk}'
