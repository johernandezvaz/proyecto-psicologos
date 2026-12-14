"""Vuelve a calcular los conteos de términos (NoteTerm) de todas las notas.

    python manage.py reprocess_note_terms          # solo las desactualizadas
    python manage.py reprocess_note_terms --all    # todas

No hace falta correrlo al desplegar: la pestaña Análisis repara sola lo desactualizado. Sirve
para dejarlo todo listo de una vez. No imprime ningún contenido de las notas.
"""
from django.core.management.base import BaseCommand

from patients.analysis.store import ensure_current, update_note_terms
from patients.analysis.text import ANALYZER_VERSION
from patients.models import Note


class Command(BaseCommand):
    help = 'Recalcula los conteos de términos de las notas para el análisis de patrones.'

    def add_arguments(self, parser):
        parser.add_argument('--all', action='store_true', help='Reprocesa todas, no solo las desactualizadas.')

    def handle(self, *args, **options):
        notes = Note.objects.all()
        if options['all']:
            total = 0
            for note in notes.iterator():
                update_note_terms(note)
                total += 1
        else:
            total = ensure_current(notes)
        self.stdout.write(self.style.SUCCESS(
            f'{total} nota{"s" if total != 1 else ""} procesada{"s" if total != 1 else ""} '
            f'(analizador versión {ANALYZER_VERSION}).'))
