"""Datos de la pestaña «Análisis» del expediente.

build_report(patient, user, options) devuelve, para las sesiones del rango elegido:
- items: los términos (o temas) más frecuentes, con su conteo por sesión, tendencia y fragmentos;
- sessions: las columnas del mapa de calor (fecha y enlace a la nota);
- bubbles: los datos que dibuja static/js/patients/analysis.js.

Tendencia: compara el promedio por sesión de la mitad reciente de las sesiones con el de la mitad
anterior. Con un cambio relativo menor que ANALYSIS_TREND_THRESHOLD (settings) se considera estable.
Las frecuencias señalan repeticiones; no interpretan nada.
"""
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field

from django.conf import settings
from django.urls import reverse

from patients.analysis.store import ensure_current
from patients.analysis.text import ANALYZER_VERSION, matches, tokenize

SNIPPET_WORDS = 12          # palabras a cada lado: ~25 en total
MAX_SNIPPETS = 5
HEAT_LEVELS = 4
WORD_SPAN = re.compile(r'\S+')
WHITESPACE = re.compile(r'\s+')

TRENDS = {
    'up': {'label': 'En aumento', 'arrow': '↑'},
    'down': {'label': 'A la baja', 'arrow': '↓'},
    'stable': {'label': 'Estable', 'arrow': '→'},
}


@dataclass
class Item:
    key: str
    label: str
    counts: list
    keys: set
    color: str = ''
    is_theme: bool = False
    terms: list = field(default_factory=list)   # tal como los escribió el psicólogo (temas)
    snippets: list = field(default_factory=list)
    trend: str = 'stable'

    @property
    def total(self):
        return sum(self.counts)

    @property
    def sessions(self):
        return sum(1 for count in self.counts if count)

    @property
    def trend_label(self):
        return TRENDS[self.trend]['label']

    @property
    def trend_arrow(self):
        return TRENDS[self.trend]['arrow']


def trend_of(counts, threshold=None):
    """'up', 'down' o 'stable' comparando la mitad reciente de las sesiones con la anterior.

    Con un número impar de sesiones, la del medio cuenta en la mitad reciente.
    """
    if threshold is None:
        threshold = settings.ANALYSIS_TREND_THRESHOLD
    half = len(counts) // 2
    older, recent = counts[:half], counts[half:]
    if not older or not recent:
        return 'stable'
    older_avg = sum(older) / len(older)
    recent_avg = sum(recent) / len(recent)
    if older_avg == 0:
        return 'up' if recent_avg > 0 else 'stable'
    change = (recent_avg - older_avg) / older_avg
    if change > threshold:
        return 'up'
    if change < -threshold:
        return 'down'
    return 'stable'


def select_notes(patient, options):
    """Notas con texto del rango, de la más antigua a la más reciente.

    Las que son solo una imagen no cuentan: serían sesiones en cero y falsearían las tendencias.
    """
    notes = patient.notes.all() if options['archivadas'] else patient.notes.active()
    notes = notes.exclude(content='')
    newest_first = notes.order_by('-session_date', '-created_at')
    rango = options['rango']
    if rango in ('5', '10'):
        return list(reversed(newest_first[:int(rango)]))
    if rango == 'fechas':
        if options.get('desde'):
            notes = notes.filter(session_date__gte=options['desde'])
        if options.get('hasta'):
            notes = notes.filter(session_date__lte=options['hasta'])
    return list(notes.order_by('session_date', 'created_at'))


def _snippet(content, start, end):
    """~25 palabras alrededor de [start, end): (antes, coincidencia, después) sin saltos de línea."""
    spans = [match.span() for match in WORD_SPAN.finditer(content)]
    first = next((i for i, (_, word_end) in enumerate(spans) if word_end > start), 0)
    last = next((i for i in range(len(spans) - 1, -1, -1) if spans[i][0] < end), len(spans) - 1)
    lo, hi = max(0, first - SNIPPET_WORDS), min(len(spans) - 1, last + SNIPPET_WORDS)
    def squash(text):
        return WHITESPACE.sub(' ', text)  # sin saltos de línea; conserva los espacios de los bordes

    return {
        'before': ('… ' if lo > 0 else '') + squash(content[spans[lo][0]:start]),
        'match': squash(content[start:end]),
        'after': squash(content[end:spans[hi][1]]) + (' …' if hi < len(spans) - 1 else ''),
    }


def attach_snippets(items, notes):
    """Hasta MAX_SNIPPETS fragmentos por término, de las notas más recientes; uno por nota primero."""
    tokens = {}
    for item in items:
        per_note = []
        for note in reversed(notes):
            if note.pk not in tokens:
                tokens[note.pk] = tokenize(note.content)
            found = matches(tokens[note.pk], item.keys)
            if found:
                per_note.append((note, found))
        picked = []
        for round_ in range(MAX_SNIPPETS):
            for note, found in per_note:
                if round_ < len(found) and len(picked) < MAX_SNIPPETS:
                    picked.append((note, found[round_]))
        for note, (start, end) in picked:
            item.snippets.append({
                **_snippet(note.content, start, end),
                'date': note.session_date,
                'url': reverse('note_detail', kwargs={'pk': note.pk}),
                'archived': note.is_archived,
            })


def build_report(patient, user, options):
    from patients.models import IgnoredTerm, Note, NoteTerm, Theme

    notes = select_notes(patient, options)
    result = {'note_count': len(notes), 'enough': len(notes) >= settings.ANALYSIS_MIN_NOTES,
              'view': options['vista'], 'items': [], 'sessions': [], 'themes_missing': False}
    if not result['enough']:
        return result

    ids = [note.pk for note in notes]
    ensure_current(Note.objects.filter(pk__in=ids))
    column = {note_id: index for index, note_id in enumerate(ids)}
    rows = (NoteTerm.objects.filter(note_id__in=ids, version=ANALYZER_VERSION).exclude(term='')
            .values_list('note_id', 'term', 'label', 'count'))

    if options['vista'] == 'temas':
        themes = list(Theme.objects.filter(psychologist=user))
        if not themes:
            result['themes_missing'] = True
            return result
        items = [Item(key=f'tema-{theme.pk}', label=theme.name, counts=[0] * len(ids), keys=theme.keys(),
                      color=theme.color, is_theme=True, terms=theme.term_list()) for theme in themes]
        owners = defaultdict(list)
        for item in items:
            for key in item.keys:
                owners[key].append(item)
        for note_id, term, _, count in rows:
            for item in owners.get(term, ()):
                item.counts[column[note_id]] += count
    else:
        ignored = set(IgnoredTerm.objects.filter(psychologist=user).values_list('term', flat=True))
        by_key, labels = {}, {}
        for note_id, term, label, count in rows:
            if term in ignored or any(part in ignored for part in term.split(' ')):
                continue
            item = by_key.get(term)
            if item is None:
                item = by_key[term] = Item(key=term, label=label, counts=[0] * len(ids), keys={term})
            item.counts[column[note_id]] += count
            if count > labels.get(term, (0, ''))[0]:
                labels[term] = (count, label)
                item.label = label
        # Un bigrama solo es «frecuente» si aparece al menos dos veces en el rango.
        items = [item for item in by_key.values() if ' ' not in item.key or item.total >= 2]

    items = [item for item in items if item.total > 0]
    items.sort(key=lambda item: (-item.total, -item.sessions, item.label))
    items = items[:settings.ANALYSIS_MAX_ITEMS]
    for item in items:
        item.trend = trend_of(item.counts)
    attach_snippets(items, notes)

    peak = max((count for item in items for count in item.counts), default=0)
    for item in items:
        item.cells = [{'count': count, 'level': math.ceil(count * HEAT_LEVELS / peak) if peak and count else 0}
                      for count in item.counts]
    result['items'] = items
    result['sessions'] = [{'date': note.session_date, 'url': reverse('note_detail', kwargs={'pk': note.pk}),
                           'archived': note.is_archived} for note in notes]
    result['has_archived'] = any(note.is_archived for note in notes)
    result['bubbles'] = [{'index': index, 'label': item.label, 'total': item.total, 'sessions': item.sessions,
                          'trend': item.trend, 'trendLabel': item.trend_label, 'arrow': item.trend_arrow,
                          'color': item.color}
                         for index, item in enumerate(items)]
    return result
