"""Genera static/img/brand/og-image.png (1200×630), la imagen que se ve al compartir un enlace.

Uso (desde la raíz del repo, con el venv activo):
    python scripts/build_og_image.py

Reproducible y sin red: solo usa los archivos del repo.
- Fuentes: static/fonts/*.woff2 (Inter y Newsreader). Se convierten a TTF en memoria con fontTools,
  que ya viene con WeasyPrint (fonttools[woff] incluye brotli).
- Logo: static/img/brand/logo.svg. Se dibuja con un intérprete mínimo de trazos SVG (M L H V C S A Z),
  suficiente para el logo; si el logo cambia de forma, revisa el resultado.
- Colores: tokens de design/DESIGN.md (canvas, ink, muted, mist-teal).

Se dibuja al doble de tamaño y se reduce al final, para que trazos y letras queden suavizados.
"""
import io
import math
import re
import sys
import xml.etree.ElementTree as ET
from itertools import pairwise
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    from fontTools.ttLib import TTFont
except ImportError:  # pragma: no cover
    sys.exit('Falta fontTools (pip install "fonttools[woff]"); viene con WeasyPrint.')

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / 'static' / 'fonts'
LOGO = ROOT / 'static' / 'img' / 'brand' / 'logo.svg'
OUTPUT = ROOT / 'static' / 'img' / 'brand' / 'og-image.png'

WIDTH, HEIGHT = 1200, 630
SCALE = 2  # supermuestreo

# Tokens de DESIGN.md
CANVAS = '#F7F6F3'
INK = '#0F1D33'
MUTED = '#5F6874'
MIST_TEAL = '#CFEFF4'
ACCENT = '#2AACC4'

WORDMARK = 'SigmundFiles'
HEADLINE = 'El expediente de tus pacientes, en orden y a salvo.'  # H1 real de la landing
TAGLINE = 'Expediente clínico para psicólogos'

MAX_BYTES = 300 * 1024


def s(value):
    """Medida de diseño (px a 1200×630) a px del lienzo supermuestreado."""
    return round(value * SCALE)


def load_font(name, size):
    font = TTFont(FONTS / f'{name}.woff2')
    font.flavor = None
    buffer = io.BytesIO()
    font.save(buffer)
    buffer.seek(0)
    return ImageFont.truetype(buffer, s(size))


# --- Logo: intérprete mínimo de trazos SVG ------------------------------------------------------

TOKEN = re.compile(r'[MmLlHhVvCcSsAaZz]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?')


def cubic(p0, p1, p2, p3, steps=24):
    for i in range(1, steps + 1):
        t = i / steps
        u = 1 - t
        yield (u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
               u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1])


def arc(p0, rx, ry, phi, large, sweep, p1):
    """Arco elíptico SVG (parametrización por extremos) como lista de puntos."""
    if rx == 0 or ry == 0:
        return [p1]
    phi = math.radians(phi)
    cos_p, sin_p = math.cos(phi), math.sin(phi)
    dx, dy = (p0[0] - p1[0]) / 2, (p0[1] - p1[1]) / 2
    x1 = cos_p * dx + sin_p * dy
    y1 = -sin_p * dx + cos_p * dy
    rx, ry = abs(rx), abs(ry)
    lam = x1 ** 2 / rx ** 2 + y1 ** 2 / ry ** 2
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx ** 2 * ry ** 2 - rx ** 2 * y1 ** 2 - ry ** 2 * x1 ** 2
    den = rx ** 2 * y1 ** 2 + ry ** 2 * x1 ** 2
    coef = math.sqrt(max(0, num / den)) * (-1 if large == sweep else 1)
    cx1, cy1 = coef * rx * y1 / ry, -coef * ry * x1 / rx
    cx = cos_p * cx1 - sin_p * cy1 + (p0[0] + p1[0]) / 2
    cy = sin_p * cx1 + cos_p * cy1 + (p0[1] + p1[1]) / 2

    def angle(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    start = angle(1, 0, (x1 - cx1) / rx, (y1 - cy1) / ry)
    delta = angle((x1 - cx1) / rx, (y1 - cy1) / ry, (-x1 - cx1) / rx, (-y1 - cy1) / ry)
    if not sweep and delta > 0:
        delta -= 2 * math.pi
    elif sweep and delta < 0:
        delta += 2 * math.pi
    steps = max(8, int(abs(delta) / (math.pi / 32)))
    points = []
    for i in range(1, steps + 1):
        t = start + delta * i / steps
        x, y = rx * math.cos(t), ry * math.sin(t)
        points.append((cos_p * x - sin_p * y + cx, sin_p * x + cos_p * y + cy))
    return points


def parse_path(d):
    """Trazo SVG -> lista de (puntos, cerrado)."""
    tokens = TOKEN.findall(d)
    subpaths, points = [], []
    pos = start = (0.0, 0.0)
    last_ctrl = None
    command = None
    i = 0

    def num():
        nonlocal i
        i += 1
        return float(tokens[i - 1])

    while i < len(tokens):
        if tokens[i].isalpha():
            command = tokens[i]
            i += 1
        rel = command.islower()
        c = command.upper()
        ox, oy = pos if rel else (0.0, 0.0)
        if c == 'M':
            if points:
                subpaths.append((points, False))
            pos = start = (ox + num(), oy + num())
            points = [pos]
            command = 'l' if rel else 'L'
            last_ctrl = None
        elif c == 'L':
            pos = (ox + num(), oy + num())
            points.append(pos)
            last_ctrl = None
        elif c == 'H':
            pos = ((pos[0] if rel else 0) + num(), pos[1])
            points.append(pos)
            last_ctrl = None
        elif c == 'V':
            pos = (pos[0], (pos[1] if rel else 0) + num())
            points.append(pos)
            last_ctrl = None
        elif c in 'CS':
            if c == 'C':
                c1 = (ox + num(), oy + num())
            else:
                c1 = (2 * pos[0] - last_ctrl[0], 2 * pos[1] - last_ctrl[1]) if last_ctrl else pos
            c2 = (ox + num(), oy + num())
            end = (ox + num(), oy + num())
            points.extend(cubic(pos, c1, c2, end))
            pos, last_ctrl = end, c2
        elif c == 'A':
            rx, ry, phi, large, sweep = num(), num(), num(), int(num()), int(num())
            end = (ox + num(), oy + num())
            points.extend(arc(pos, rx, ry, phi, large, sweep, end))
            pos = end
            last_ctrl = None
        elif c == 'Z':
            subpaths.append((points, True))
            points, pos, last_ctrl = [start], start, None
    if len(points) > 1:
        subpaths.append((points, False))
    return subpaths


def draw_logo(image, left, top, size):
    """Dibuja logo.svg con su viewBox escalado a `size` px de lado."""
    ns = {'svg': 'http://www.w3.org/2000/svg'}
    root = ET.parse(LOGO).getroot()
    vb = [float(v) for v in root.get('viewBox').split()]
    group = root.find('svg:g', ns)
    tx, ty = (float(v) for v in re.findall(r'-?\d+\.?\d*', group.get('transform', 'translate(0 0)')))
    factor = size / vb[2]
    width = float(group.get('stroke-width')) * factor
    draw = ImageDraw.Draw(image)

    def to_canvas(point):
        return (left + (point[0] + tx - vb[0]) * factor, top + (point[1] + ty - vb[1]) * factor)

    for path in group.findall('svg:path', ns):
        fill = path.get('fill', group.get('fill'))
        stroke = path.get('stroke', group.get('stroke'))
        for points, closed in parse_path(path.get('d')):
            pts = [to_canvas(p) for p in points]
            if fill and fill != 'none':
                draw.polygon(pts, fill=fill)
            if stroke and stroke != 'none':
                line = pts + [pts[0]] if closed else pts
                radius = width / 2
                # Segmento a segmento con un pincel redondo en cada vértice: uniones y remates
                # redondos (stroke-linejoin/linecap: round) sin las puntas que deja joint='curve'.
                for a, b in pairwise(line):
                    draw.line((a, b), fill=stroke, width=round(width))
                for x, y in line:
                    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=stroke)


# --- Texto ----------------------------------------------------------------------------------------

def draw_text(draw, xy, text, font, fill, tracking=0.0):
    """Texto con tracking (px de diseño) respetando el kerning de la fuente."""
    if not tracking:
        draw.text(xy, text, font=font, fill=fill)
        return
    x, y = xy
    for index, char in enumerate(text):
        offset = font.getlength(text[:index]) + s(tracking) * index
        draw.text((x + offset, y), char, font=font, fill=fill)


def wrap(text, font, max_width):
    lines, line = [], ''
    for word in text.split():
        candidate = f'{line} {word}'.strip()
        if font.getlength(candidate) <= max_width or not line:
            line = candidate
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return lines


def build():
    image = Image.new('RGB', (s(WIDTH), s(HEIGHT)), CANVAS)

    # Orbe mist-teal, muy difuminado, detrás del texto (DESIGN.md › hero-band).
    orb = Image.new('L', image.size, 0)
    ImageDraw.Draw(orb).ellipse((s(760), s(-260), s(1380), s(360)), fill=255)
    orb = orb.filter(ImageFilter.GaussianBlur(s(110)))
    image.paste(Image.new('RGB', image.size, MIST_TEAL), mask=orb.point(lambda v: v * 0.85))

    draw = ImageDraw.Draw(image)

    # Logo a la izquierda, centrado en vertical.
    logo_size = 300
    draw_logo(image, s(64), s((HEIGHT - logo_size) / 2), s(logo_size))

    # Columna de texto.
    left = s(410)
    max_width = s(WIDTH - 410 - 72)
    wordmark = load_font('newsreader-latin-400', 40)
    headline = load_font('newsreader-latin-300', 58)
    tagline = load_font('inter-latin-400', 26)

    lines = wrap(HEADLINE, headline, max_width)
    headline_leading = s(58 * 1.14)
    gap_after_wordmark, gap_after_headline = s(30), s(34)
    block = (s(40 * 1.2) + gap_after_wordmark + headline_leading * len(lines)
             + gap_after_headline + s(26 * 1.4))
    y = (s(HEIGHT) - block) / 2

    draw_text(draw, (left, y), WORDMARK, wordmark, INK, tracking=-0.4)
    y += s(40 * 1.2) + gap_after_wordmark
    for line in lines:
        draw_text(draw, (left, y), line, headline, INK, tracking=-0.9)
        y += headline_leading
    y += gap_after_headline - s(6)
    # Filete turquesa corto: detalle gráfico del acento (nunca texto), como en el logo.
    draw.rounded_rectangle((left, y, left + s(48), y + s(4)), radius=s(2), fill=ACCENT)
    y += s(22)
    draw_text(draw, (left, y), TAGLINE, tagline, MUTED, tracking=0.15)

    image = image.resize((WIDTH, HEIGHT), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, 'PNG', optimize=True)
    if buffer.tell() > MAX_BYTES:
        # Paleta adaptativa: mismo aspecto con mucho menos peso.
        buffer = io.BytesIO()
        image.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(
            buffer, 'PNG', optimize=True)
    if buffer.tell() > MAX_BYTES:
        sys.exit(f'og-image.png pesa {buffer.tell() // 1024} KB (máximo {MAX_BYTES // 1024} KB).')
    OUTPUT.write_bytes(buffer.getvalue())
    print(f'{OUTPUT.relative_to(ROOT)}: {WIDTH}×{HEIGHT}, {buffer.tell() // 1024} KB')


if __name__ == '__main__':
    build()
