"""Genera las capturas de la landing en static/img/landing/*.webp, con datos ficticios.

Uso (desde la raíz del repo, con el venv activo):
    python scripts/build_landing_capture.py

Reproducible y sin red: dibuja con Pillow una versión fiel y simplificada de las pantallas
reales (DESIGN.md v2), con las fuentes del repo (Figtree en static/fonts) y los tokens de diseño.
Ningún dato es real: nombres, fechas y textos son inventados.

Salidas (al doble de su tamaño en pantalla, para pantallas de alta densidad):
    expediente.webp   Expediente: encabezado, pestañas, última nota y summary-rail (hero).
    pacientes.webp    Lista de pacientes: search-pill y tarjetas.
    nota.webp         Editor de nota con dictado y borrador guardado.
Si cambias el tamaño de una captura, actualiza width/height en templates/landing.html.
"""
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    from fontTools.ttLib import TTFont
except ImportError:  # pragma: no cover
    sys.exit('Falta fontTools (pip install "fonttools[woff]"); viene con WeasyPrint.')

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / 'static' / 'fonts'
OUT = ROOT / 'static' / 'img' / 'landing'

DRAW = 4    # se dibuja a 4× y se reduce a OUTPUT× para suavizar trazos y letras
OUTPUT = 2  # 2×: nítida en pantallas retina

# Tokens de design/DESIGN.md (v2)
CANVAS = '#FFFFFF'
SURFACE_SOFT = '#F7F7F5'
SURFACE_STRONG = '#F0EFEC'
HAIRLINE = '#E4E2DE'
BORDER_STRONG = '#C9C6C0'
INK = '#1C2230'
BODY = '#4A4F57'
MUTED = '#5E636B'
MUTED_SOFT = '#8B9097'
PRIMARY = '#0E6F82'
PRIMARY_ACTIVE = '#0F5F70'
PRIMARY_SOFT = '#E3F2F5'
NAVY = '#1A3560'
NAVY_SOFT = '#E8ECF3'
ACCENT = '#2AACC4'
SAND = '#F6EEDC'
CLAY_INK = '#A64B14'
TINTS = [('#E3F2F5', '#0F5F70'), ('#E8ECF3', '#1A3560'), ('#FBEDE4', '#8A3F14'),
         ('#E8F2EC', '#1A7046'), ('#F6EEDC', '#6B4A00')]

_fonts = {}


def font(weight, size):
    key = (weight, size)
    if key not in _fonts:
        data = TTFont(FONTS / f'figtree-latin-{weight}.woff2')
        data.flavor = None
        buffer = io.BytesIO()
        data.save(buffer)
        buffer.seek(0)
        _fonts[key] = ImageFont.truetype(buffer, round(size * DRAW))
    return _fonts[key]


class Canvas:
    """Lienzo en unidades de diseño (px CSS); dibuja a DRAW× por dentro."""

    def __init__(self, width, height):
        self.width, self.height = width, height
        self.image = Image.new('RGB', (width * DRAW, height * DRAW), CANVAS)
        self.draw = ImageDraw.Draw(self.image)

    @staticmethod
    def s(v):
        return round(v * DRAW)

    def box(self, x, y, w, h, radius=0, fill=None, outline=None, width=1):
        s = self.s
        self.draw.rounded_rectangle((s(x), s(y), s(x + w), s(y + h)), radius=s(radius),
                                    fill=fill, outline=outline, width=s(width) if outline else 0)

    def circle(self, cx, cy, r, fill=None, outline=None, width=1):
        s = self.s
        self.draw.ellipse((s(cx - r), s(cy - r), s(cx + r), s(cy + r)), fill=fill,
                          outline=outline, width=s(width) if outline else 0)

    def line(self, x1, y1, x2, y2, fill=HAIRLINE, width=1):
        s = self.s
        self.draw.line((s(x1), s(y1), s(x2), s(y2)), fill=fill, width=s(width))

    def text(self, x, y, value, weight=400, size=14, fill=INK, anchor='la'):
        self.draw.text((self.s(x), self.s(y)), value, font=font(weight, size), fill=fill, anchor=anchor)
        return font(weight, size).getlength(value) / DRAW

    def underline(self, x, y, value, weight=600, size=14, fill=INK):
        width = self.text(x, y, value, weight, size, fill)
        self.line(x, y + size + 2, x + width, y + size + 2, fill=fill, width=1)
        return width

    def paragraph(self, x, y, value, max_width, weight=400, size=14, fill=BODY, leading=1.55, max_lines=None):
        words, line, lines = value.split(), '', []
        f = font(weight, size)
        for word in words:
            candidate = f'{line} {word}'.strip()
            if f.getlength(candidate) / DRAW <= max_width or not line:
                line = candidate
            else:
                lines.append(line)
                line = word
        lines.append(line)
        if max_lines and len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1].rstrip('.,') + '…'
        for i, text in enumerate(lines):
            self.text(x, y + i * size * leading, text, weight, size, fill)
        return y + len(lines) * size * leading

    def avatar(self, cx, cy, r, initials, tint=0, size=None):
        bg, ink = TINTS[tint]
        self.circle(cx, cy, r, fill=bg)
        self.text(cx, cy, initials, 600, size or r * 0.7, ink, anchor='mm')

    def badge(self, x, y, label, bg, ink, icon=None):
        w = font(600, 12).getlength(label) / DRAW + 20 + (16 if icon else 0)
        self.box(x, y, w, 22, radius=11, fill=bg)
        tx = x + 10
        if icon == 'lock':
            self.box(tx, y + 10, 9, 7, radius=1.5, outline=ink, width=1.4)
            self.draw.arc((self.s(tx + 1.5), self.s(y + 5), self.s(tx + 7.5), self.s(y + 13)), 180, 360,
                          fill=ink, width=self.s(1.4))
            tx += 15
        elif icon == 'dot':
            self.circle(tx + 3.5, y + 11, 3.5, fill=ink)
            tx += 13
        elif icon == 'clock':
            self.circle(tx + 5, y + 11, 5, outline=ink, width=1.4)
            self.line(tx + 5, y + 8, tx + 5, y + 11, fill=ink, width=1.4)
            self.line(tx + 5, y + 11, tx + 7, y + 12.5, fill=ink, width=1.4)
            tx += 15
        self.text(tx, y + 11, label, 600, 12, ink, anchor='lm')
        return w

    def button(self, x, y, label, primary=True, h=40, icon=None):
        w = font(600, 14).getlength(label) / DRAW + 32 + (20 if icon else 0)
        if primary == 'active':  # dictation-toggle encendido
            self.box(x, y, w, h, radius=8, fill=PRIMARY_SOFT, outline=PRIMARY)
            color = PRIMARY_ACTIVE
        elif primary:
            self.box(x, y, w, h, radius=8, fill=PRIMARY)
            color = CANVAS
        else:
            self.box(x, y, w, h, radius=8, fill=CANVAS, outline=INK)
            color = INK
        tx = x + 16
        if icon == 'plus':
            self.line(tx + 6, y + h / 2 - 6, tx + 6, y + h / 2 + 6, fill=color, width=1.8)
            self.line(tx, y + h / 2, tx + 12, y + h / 2, fill=color, width=1.8)
            tx += 20
        elif icon == 'mic':
            self.box(tx + 3, y + h / 2 - 8, 7, 11, radius=3.5, outline=color, width=1.6)
            self.draw.arc((self.s(tx), self.s(y + h / 2 - 5), self.s(tx + 13), self.s(y + h / 2 + 6)), 0, 180,
                          fill=color, width=self.s(1.6))
            self.line(tx + 6.5, y + h / 2 + 6, tx + 6.5, y + h / 2 + 9, fill=color, width=1.6)
            tx += 20
        self.text(tx, y + h / 2, label, 600, 14, color, anchor='lm')
        return w

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        image = self.image.resize((self.width * OUTPUT, self.height * OUTPUT), Image.LANCZOS)
        path = OUT / f'{name}.webp'
        image.save(path, 'WEBP', quality=86, method=6)
        print(f'{path.relative_to(ROOT)}: {image.width}×{image.height}, {path.stat().st_size // 1024} KB '
              f'(en pantalla: {self.width}×{self.height})')


NOTE = ('Llega puntual y con mejor ánimo. Cuenta que esta semana durmió mejor después de ajustar '
        'la rutina de la noche. En la escuela tuvo un desacuerdo con un compañero y lo resolvió '
        'hablando con la maestra. Practicamos de nuevo la respiración en cuatro tiempos.')


def expediente():
    c = Canvas(640, 480)
    # Ruta
    c.circle(42, 34, 14, fill=SURFACE_STRONG)
    c.line(36, 34, 48, 34, fill=INK, width=1.6)
    c.line(36, 34, 41, 29, fill=INK, width=1.6)
    c.line(36, 34, 41, 39, fill=INK, width=1.6)
    w = c.text(66, 34, 'Pacientes', 400, 13, MUTED, anchor='lm')
    c.text(66 + w + 8, 34, '›', 400, 13, MUTED, anchor='lm')
    c.text(66 + w + 20, 34, 'Expediente', 500, 13, INK, anchor='lm')
    # Encabezado del paciente
    c.avatar(64, 100, 36, 'MG', tint=0, size=22)
    c.text(116, 72, 'Mariana Gómez', 600, 22)
    c.text(116, 102, '11 años · Paciente desde mar 2026', 400, 13, MUTED)
    c.badge(116, 124, 'Confidencial', NAVY_SOFT, NAVY, icon='lock')
    c.button(498, 80, 'Nueva nota', icon='plus')
    # Pestañas
    x = 28
    for label, active in [('Resumen', True), ('Datos', False), ('Historial médico', False),
                          ('Familia', False), ('Notas', False)]:
        w = c.text(x, 176, label, 600 if active else 500, 14, INK if active else MUTED)
        if active:
            c.line(x, 198, x + w, 198, fill=INK, width=2)
        x += w + 22
    c.box(x - 16, 175, 22, 18, radius=9, fill=SURFACE_STRONG)
    c.text(x - 5, 184, '12', 600, 11, INK, anchor='mm')
    c.line(28, 199, 612, 199)
    # Columna principal
    c.text(28, 222, '¿Qué pasó la última vez?', 600, 17)
    c.text(28, 256, 'Jueves 4 de diciembre 2026', 600, 14)
    c.text(222, 256, '50 min', 400, 13, MUTED)
    y = c.paragraph(28, 280, NOTE, 330, size=13.5, max_lines=4)
    c.underline(28, y + 6, 'Leer nota', 600, 13.5)
    c.line(28, y + 42, 370, y + 42)
    c.text(28, y + 60, 'Antecedentes presentes', 600, 17)
    c.badge(28, y + 94, 'Presente', PRIMARY_SOFT, PRIMARY_ACTIVE, icon='dot')
    c.text(124, y + 105, 'Asma o alergias', 400, 13.5, INK, anchor='lm')
    # summary-rail
    rx, ry, rw, rh = 398, 220, 214, 236
    for spread, alpha in ((10, '#F4F4F3'), (6, '#EEEEEC'), (2, '#E8E8E6')):
        c.box(rx - spread / 3, ry - spread / 6, rw + spread * 2 / 3, rh + spread, radius=14 + spread / 3,
              fill=alpha)
    c.box(rx, ry, rw, rh, radius=14, fill=CANVAS, outline='#ECEBE8')
    c.text(rx + 20, ry + 58, '12', 700, 40, anchor='ls')
    c.text(rx + 76, ry + 58, 'notas de sesión', 600, 13, anchor='ls')
    c.text(rx + 20, ry + 72, 'Última sesión: 4 de diciembre', 400, 12, MUTED)
    c.line(rx + 20, ry + 98, rx + rw - 20, ry + 98)
    w = c.text(rx + 20, ry + 112, 'Expediente ', 400, 13)
    w += c.text(rx + 20 + w, ry + 112, '75%', 600, 13)
    c.text(rx + 20 + w, ry + 112, ' completo', 400, 13)
    c.box(rx + 20, ry + 138, rw - 40, 7, radius=3.5, fill=SURFACE_STRONG)
    c.box(rx + 20, ry + 138, (rw - 40) * 0.75, 7, radius=3.5, fill=PRIMARY)
    c.text(rx + 20, ry + 156, 'Falta: familia.', 400, 12, MUTED)
    c.line(rx + 20, ry + 184, rx + rw - 20, ry + 184)
    c.text(rx + 20, ry + 198, 'Nacimiento', 400, 12, MUTED)
    c.text(rx + rw - 20, ry + 198, '2 abr 2015', 400, 12, INK, anchor='ra')
    c.save('expediente')


def pacientes():
    c = Canvas(560, 420)
    c.text(24, 26, 'Pacientes', 600, 22)
    c.text(24, 58, '24 pacientes', 400, 13, MUTED)
    # search-pill
    c.box(24, 90, 512, 48, radius=24, fill='#EEEEEC')
    c.box(24, 88, 512, 48, radius=24, fill=CANVAS, outline=HAIRLINE)
    c.circle(50, 112, 6, outline=MUTED, width=1.6)
    c.line(54.5, 116.5, 59, 121, fill=MUTED, width=1.6)
    c.text(70, 112, 'Buscar por nombre', 400, 14, MUTED_SOFT, anchor='lm')
    c.circle(512, 112, 17, fill=PRIMARY)
    c.circle(510, 110, 5.5, outline=CANVAS, width=1.8)
    c.line(514, 114, 518, 118, fill=CANVAS, width=1.8)
    # chips
    c.box(24, 152, 70, 28, radius=14, fill=SURFACE_SOFT, outline=INK)
    c.text(59, 166, 'Activos', 600, 12, INK, anchor='mm')
    c.box(102, 152, 128, 28, radius=14, fill=CANVAS, outline=HAIRLINE)
    c.text(166, 166, 'Ver archivados (3)', 600, 12, INK, anchor='mm')
    people = [('Mariana Gómez', '11 años', '4 dic', 0), ('Tomás Rivera', '9 años', '3 dic', 3),
              ('Lucía Navarro', '14 años', '2 dic', 2), ('Andrés Peña', '16 años', '28 nov', 1),
              ('Paula Ortiz', '12 años', '27 nov', 4), ('Iker Salas', '10 años', '25 nov', 0)]
    for i, (name, age, last, tint) in enumerate(people):
        col, row = i % 3, i // 3
        x, y = 24 + col * 174, 194 + row * 112
        c.box(x, y, 162, 106, radius=14, fill=CANVAS, outline=HAIRLINE)
        c.avatar(x + 32, y + 30, 16, ''.join(p[0] for p in name.split()), tint=tint, size=11.5)
        c.text(x + 16, y + 52, name, 600, 13.5)
        c.text(x + 16, y + 70, age, 400, 11.5, MUTED)
        c.text(x + 16, y + 84, f'Última sesión: {last}', 400, 11.5, MUTED)
    c.save('pacientes')


def nota():
    c = Canvas(560, 420)
    c.text(24, 24, 'Nueva nota', 600, 22)
    c.text(24, 56, 'Mariana Gómez', 400, 13, MUTED)
    c.box(24, 86, 512, 314, radius=14, fill=CANVAS, outline=HAIRLINE)
    # Fecha y duración
    c.text(44, 106, 'Fecha de la sesión', 600, 12)
    c.box(44, 124, 180, 40, radius=8, fill=CANVAS, outline=BORDER_STRONG)
    c.text(58, 144, '11/12/2026', 400, 13.5, INK, anchor='lm')
    c.text(240, 106, 'Duración (minutos)', 600, 12)
    c.box(240, 124, 110, 40, radius=8, fill=CANVAS, outline=BORDER_STRONG)
    c.text(254, 144, '50', 400, 13.5, INK, anchor='lm')
    # Barra del editor
    c.text(44, 184, 'Nota', 600, 12)
    c.text(394, 192, 'Borrador guardado · 10:42', 400, 11.5, MUTED, anchor='rm')
    c.button(406, 176, 'Dictando…', primary='active', h=32, icon='mic')
    # Texto de la nota
    c.box(44, 218, 472, 120, radius=14, fill=CANVAS, outline=INK, width=1.5)
    c.paragraph(60, 232, NOTE, 440, size=14, fill=INK, leading=1.6, max_lines=4)
    c.button(410, 350, 'Guardar nota', h=36)
    c.button(290, 350, 'Cancelar', primary=False, h=36)
    c.save('nota')


if __name__ == '__main__':
    expediente()
    pacientes()
    nota()
