"""Procesamiento de texto en español, puro Python y sin descargas en tiempo de ejecución.

Cada palabra pasa por: minúsculas → lema (simplemma, con acentos para acertar) → sin acentos.
La forma sin acentos es la *clave* que se cuenta y se compara ("mama" y "mamá" son lo mismo);
la forma con acentos es la *etiqueta* que se muestra.

Se cuentan:
Correcciones de lemas propias: lemas_es.txt («amiga» no es el verbo «amigar»).

- palabras sueltas que no son vacías (stopwords_es.txt) ni clínicas sin valor (clinical_es.txt);
- bigramas dentro de la misma frase cuya segunda palabra es de contenido y la primera también, o
  es una de BIGRAM_OPENERS ("no quiere", "su mamá").

Si cambias las listas o estas reglas, sube ANALYZER_VERSION: las notas se vuelven a procesar
solas la próxima vez que alguien abra la pestaña Análisis (store.ensure_current).
"""
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import simplemma

ANALYZER_VERSION = 1
MIN_WORD_LENGTH = 3
MAX_TERM_LENGTH = 80

# Palabras vacías que sí aportan sentido al abrir un bigrama.
BIGRAM_OPENERS = frozenset({'no', 'nunca', 'su', 'sus', 'mi', 'mis', 'sin', 'muy', 'tan', 'mas', 'menos'})

# Letras del español (incluye ü y ñ). Los números y signos no cuentan.
WORD = re.compile(r"[a-záéíóúüñ]+", re.IGNORECASE)
# La puntuación corta las frases: un bigrama nunca cruza un punto, coma o salto de línea.
SENTENCE_BREAK = re.compile(r'[.,;:!?¡¿()\[\]"«»\n\r]+')

HERE = Path(__file__).resolve().parent


def fold(text):
    """Minúsculas y sin acentos: 'Mamá' -> 'mama'. La ñ también se pliega ('sueño' -> 'sueno')."""
    decomposed = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(ch for ch in decomposed if not unicodedata.combining(ch))


def _load_list(name):
    words = set()
    for line in (HERE / name).read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            words.add(fold(line))
    return frozenset(words)


def _load_lemmas(name):
    lemmas = {}
    for line in (HERE / name).read_text(encoding='utf-8').splitlines():
        parts = line.split()
        if len(parts) == 2 and not line.lstrip().startswith('#'):
            lemmas[parts[0].casefold()] = parts[1].casefold()
    return lemmas


STOPWORDS = _load_list('stopwords_es.txt')
CLINICAL_NOISE = _load_list('clinical_es.txt')
LEMMA_FIXES = _load_lemmas('lemas_es.txt')


@lru_cache(maxsize=50_000)
def lemma(word):
    """Lema en minúsculas, con acentos. 'dormía' -> 'dormir', 'preocupaciones' -> 'preocupación'."""
    word = word.casefold()
    return LEMMA_FIXES.get(word) or simplemma.lemmatize(word, lang='es').casefold()


@dataclass(frozen=True)
class Token:
    start: int          # posición en el texto original (para los fragmentos)
    end: int
    surface: str        # tal como aparece, en minúsculas
    key: str            # lema sin acentos: lo que se cuenta
    label: str          # lema con acentos: lo que se muestra
    sentence: int       # número de frase (los bigramas no la cruzan)

    @property
    def is_stopword(self):
        return fold(self.surface) in STOPWORDS or self.key in STOPWORDS

    @property
    def is_content(self):
        return (not self.is_stopword and self.key not in CLINICAL_NOISE
                and len(self.key) >= MIN_WORD_LENGTH)


def tokenize(text):
    """Palabras del texto con su posición, lema y frase."""
    tokens = []
    sentence = 0
    position = 0
    for piece in SENTENCE_BREAK.split(text or ''):
        start = (text or '').find(piece, position)
        position = start + len(piece)
        for match in WORD.finditer(piece):
            surface = match.group(0).casefold()
            label = lemma(surface)
            tokens.append(Token(start + match.start(), start + match.end(), surface, fold(label), label, sentence))
        sentence += 1
    return tokens


def bigram_key(first, second):
    return f'{first.key if first.is_content else fold(first.surface)} {second.key}'


def bigram_label(first, second):
    return f'{first.label if first.is_content else first.surface} {second.surface}'


def bigrams(tokens):
    """Pares (primero, segundo) de palabras seguidas en la misma frase que forman un bigrama válido."""
    for first, second in zip(tokens, tokens[1:], strict=False):
        if first.sentence != second.sentence or not second.is_content:
            continue
        if first.is_content or fold(first.surface) in BIGRAM_OPENERS:
            yield first, second


def extract_terms(text):
    """{clave: (etiqueta, conteo)} de una nota: palabras de contenido y bigramas."""
    counts = Counter()
    labels = {}
    label_votes = {}
    tokens = tokenize(text)
    for token in tokens:
        if token.is_content:
            counts[token.key] += 1
            labels.setdefault(token.key, token.label)
    for first, second in bigrams(tokens):
        key = bigram_key(first, second)[:MAX_TERM_LENGTH]
        counts[key] += 1
        votes = label_votes.setdefault(key, Counter())
        votes[bigram_label(first, second)] += 1
    for key, votes in label_votes.items():
        labels[key] = votes.most_common(1)[0][0]
    return {key: (labels[key][:MAX_TERM_LENGTH], count) for key, count in counts.items()}


def normalize_term(text):
    """Clave de un término escrito por el psicólogo (temas, ignorados): una o dos palabras.

    'Duerme' -> 'dormir'; 'su mamá' -> 'su mama'; 'no quería' -> 'no querer'. Devuelve '' si no
    queda ninguna palabra.
    """
    tokens = tokenize(text)
    if not tokens:
        return ''
    if len(tokens) == 1:
        return tokens[0].key
    first, second = tokens[0], tokens[1]
    if first.is_content or fold(first.surface) in BIGRAM_OPENERS:
        return bigram_key(first, second)
    return f'{fold(first.surface)} {second.key}'


def matches(tokens, keys):
    """Posiciones (inicio, fin) en el texto de cada aparición de alguna de las claves."""
    singles = {key for key in keys if ' ' not in key}
    pairs = {key for key in keys if ' ' in key}
    found = []
    for token in tokens:
        if token.key in singles:
            found.append((token.start, token.end))
    if pairs:
        for first, second in zip(tokens, tokens[1:], strict=False):
            if first.sentence == second.sentence and bigram_key(first, second) in pairs:
                found.append((first.start, second.end))
    return sorted(found)
