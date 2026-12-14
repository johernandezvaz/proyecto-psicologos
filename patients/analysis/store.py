"""Conteos de términos por nota (NoteTerm): se guardan al crear o editar y se reparan solos.

- update_note_terms(note): recalcula una nota (síncrono; unos milisegundos).
- Señal post_save de Note: llama a update_note_terms salvo cuando solo cambia archived_at
  (archivar o restaurar no toca el texto; las archivadas se excluyen al consultar).
- ensure_current(notes): reprocesa las notas sin conteos de la versión actual del analizador.
  La pestaña Análisis lo llama antes de calcular, así que subir ANALYZER_VERSION no exige correr
  ningún comando en el servidor (Render sin Shell).
"""
from django.db import transaction
from django.db.models.signals import post_save

from patients.analysis.text import ANALYZER_VERSION, extract_terms


def update_note_terms(note):
    from patients.models import NoteTerm

    terms = extract_terms(note.content)
    with transaction.atomic():
        NoteTerm.objects.filter(note=note).delete()
        NoteTerm.objects.bulk_create([
            NoteTerm(note=note, term=key, label=label, count=count, version=ANALYZER_VERSION)
            for key, (label, count) in terms.items()
        ])
        # Una nota sin términos de contenido deja una fila vacía como marca de «ya procesada».
        if not terms:
            NoteTerm.objects.create(note=note, term='', label='', count=0, version=ANALYZER_VERSION)


def ensure_current(notes):
    """Procesa las notas del queryset que no tengan conteos de la versión actual. Devuelve cuántas."""
    from patients.models import NoteTerm

    current = NoteTerm.objects.filter(version=ANALYZER_VERSION).values('note_id')
    stale = list(notes.exclude(pk__in=current))
    for note in stale:
        update_note_terms(note)
    return len(stale)


def on_note_saved(sender, instance, created, update_fields=None, raw=False, **kwargs):
    if raw:
        return  # loaddata
    if update_fields is not None and set(update_fields) <= {'archived_at', 'updated_at'}:
        return
    update_note_terms(instance)


def connect_signals():
    from patients.models import Note

    post_save.connect(on_note_saved, sender=Note, dispatch_uid='patients.analysis.note_terms')
