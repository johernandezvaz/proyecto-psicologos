/* Pestaña Análisis: dibuja las burbujas (SVG) y enlaza burbujas, mapa de calor y detalle.
 *
 * - Datos: #analysis-data (json_script). Sin librerías ni CDNs.
 * - CSP: sin estilos en línea; el SVG se arma con atributos y clases (analysis.css).
 * - Accesible: cada burbuja es un botón enfocable (Tab, flechas, Enter/Espacio). La tabla de
 *   datos queda para lectores de pantalla. Sin JS se ven la tabla y todos los detalles.
 * - Sin animaciones: el diseño se calcula una sola vez (prefers-reduced-motion no cambia nada).
 */
(function () {
    'use strict';

    var SVG_NS = 'http://www.w3.org/2000/svg';
    var MAX_WIDTH = 720;
    var GAP = 6;

    var dataNode = document.getElementById('analysis-data');
    var host = document.querySelector('[data-analysis-bubbles]');
    if (!dataNode || !host) return;

    var bubbles;
    try {
        bubbles = JSON.parse(dataNode.textContent) || [];
    } catch (error) {
        return;
    }
    if (!bubbles.length) return;

    // El diseño se arma al ancho real del contenedor para que el texto no se encoja en móvil.
    host.hidden = false;
    var WIDTH = Math.min(MAX_WIDTH, Math.max(280, host.clientWidth || MAX_WIDTH));
    var narrow = WIDTH < 520;
    var MIN_R = narrow ? 22 : 26;
    var MAX_R = narrow ? 58 : 78;
    var ASPECT = narrow ? 1 : 1.5;   // la espiral es más ancha que alta solo en pantallas anchas

    var details = Array.prototype.slice.call(document.querySelectorAll('[data-analysis-detail]'));
    var rows = Array.prototype.slice.call(document.querySelectorAll('[data-analysis-row]'));

    function el(name, attrs) {
        var node = document.createElementNS(SVG_NS, name);
        Object.keys(attrs || {}).forEach(function (key) { node.setAttribute(key, attrs[key]); });
        return node;
    }

    // Área proporcional a las menciones (radio ∝ raíz): 12 y 13 menciones se ven casi iguales.
    // MIN_R solo garantiza que la etiqueta quepa.
    var maxTotal = Math.max.apply(null, bubbles.map(function (b) { return b.total; }));
    bubbles.forEach(function (b) {
        b.r = Math.max(MIN_R, MAX_R * Math.sqrt(b.total / maxTotal));
    });

    // Empaquetado simple y determinista: de la más grande a la más pequeña, cada una en el primer
    // punto libre de una espiral alrededor del centro.
    var placed = [];
    bubbles.slice().sort(function (a, b) { return b.r - a.r; }).forEach(function (b) {
        if (!placed.length) {
            b.x = 0; b.y = 0; placed.push(b); return;
        }
        for (var step = 0; step < 4000; step++) {
            var angle = step * 0.35;
            var dist = 4 + step * 0.9;
            var x = Math.cos(angle) * dist * ASPECT;
            var y = Math.sin(angle) * dist;
            var free = placed.every(function (p) {
                var dx = p.x - x, dy = p.y - y;
                return Math.sqrt(dx * dx + dy * dy) >= p.r + b.r + GAP;
            });
            if (free) { b.x = x; b.y = y; break; }
        }
        placed.push(b);
    });

    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    placed.forEach(function (b) {
        minX = Math.min(minX, b.x - b.r); maxX = Math.max(maxX, b.x + b.r);
        minY = Math.min(minY, b.y - b.r); maxY = Math.max(maxY, b.y + b.r);
    });
    var pad = 8;
    var width = Math.max(WIDTH, maxX - minX + pad * 2);
    var height = maxY - minY + pad * 2;
    var offsetX = (width - (maxX - minX)) / 2 - minX;
    var offsetY = pad - minY;

    var svg = el('svg', {
        viewBox: '0 0 ' + Math.round(width) + ' ' + Math.round(height),
        role: 'group',
        'aria-label': 'Burbujas: tamaño según menciones, color y flecha según tendencia',
    });

    function shorten(text, r, size) {
        var fits = Math.max(3, Math.floor((r * 1.7) / (size * 0.56)));
        return text.length > fits ? text.slice(0, fits - 1) + '…' : text;
    }

    var nodes = bubbles.map(function (b) {
        var cx = b.x + offsetX, cy = b.y + offsetY;
        var g = el('g', {
            class: 'bubble bubble--' + b.trend,
            tabindex: '-1',
            role: 'button',
            'aria-pressed': 'false',
            'aria-label': b.label + ': ' + b.total + (b.total === 1 ? ' mención' : ' menciones') +
                ' en ' + b.sessions + (b.sessions === 1 ? ' sesión' : ' sesiones') + ', ' + b.trendLabel.toLowerCase(),
            'data-index': String(b.index),
        });
        var title = el('title');
        title.textContent = b.label + ' · ' + b.total + ' · ' + b.trendLabel;
        g.appendChild(title);
        g.appendChild(el('circle', { class: 'bubble__ring', cx: cx, cy: cy, r: b.r + 4 }));
        g.appendChild(el('circle', { class: 'bubble__circle', cx: cx, cy: cy, r: b.r }));
        var size = Math.max(11, Math.min(17, b.r / 3.4));
        var label = el('text', { class: 'bubble__label', x: cx, y: cy - 2, 'font-size': size.toFixed(1) });
        label.textContent = shorten(b.label, b.r, size);
        g.appendChild(label);
        var count = el('text', { class: 'bubble__count', x: cx, y: cy + size, 'font-size': (size * 0.85).toFixed(1) });
        count.textContent = b.arrow + ' ' + b.total;
        g.appendChild(count);
        svg.appendChild(g);
        return g;
    });

    // Orden de tabulación = orden de frecuencia (el de la tabla), no el de la espiral.
    nodes.sort(function (a, b) { return Number(a.dataset.index) - Number(b.dataset.index); });

    host.appendChild(svg);
    var help = document.querySelector('[data-analysis-bubbles-help]');
    if (help) help.hidden = false;
    var table = document.querySelector('[data-analysis-table]');
    if (table) table.classList.add('visually-hidden');

    function select(index, focusDetail) {
        nodes.forEach(function (node) {
            var on = Number(node.dataset.index) === index;
            node.classList.toggle('is-selected', on);
            node.setAttribute('aria-pressed', on ? 'true' : 'false');
            node.setAttribute('tabindex', on ? '0' : '-1');
        });
        rows.forEach(function (row) {
            row.classList.toggle('is-selected', Number(row.dataset.analysisRow) === index);
        });
        details.forEach(function (detail) {
            detail.hidden = Number(detail.dataset.analysisDetail) !== index;
        });
        if (focusDetail) {
            var target = details.filter(function (d) { return !d.hidden; })[0];
            if (target) {
                target.scrollIntoView({ block: 'nearest' });
                target.focus({ preventScroll: true });
            }
        }
    }

    nodes.forEach(function (node, position) {
        var index = Number(node.dataset.index);
        node.addEventListener('click', function () { select(index, false); node.focus(); });
        node.addEventListener('keydown', function (event) {
            var next = null;
            if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = nodes[(position + 1) % nodes.length];
            if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = nodes[(position - 1 + nodes.length) % nodes.length];
            if (event.key === 'Home') next = nodes[0];
            if (event.key === 'End') next = nodes[nodes.length - 1];
            if (next) {
                event.preventDefault();
                nodes.forEach(function (n) { n.setAttribute('tabindex', n === next ? '0' : '-1'); });
                next.focus();
                return;
            }
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                select(index, true);
            }
        });
    });

    // Enlaces de la tabla y del mapa de calor: muestran el detalle en vez de saltar entre todos.
    Array.prototype.forEach.call(document.querySelectorAll('[data-analysis-select]'), function (link) {
        link.addEventListener('click', function (event) {
            event.preventDefault();
            select(Number(link.dataset.analysisSelect), true);
        });
    });

    var initial = Number((location.hash.match(/^#detalle-(\d+)$/) || [])[1] || 0);
    select(initial < bubbles.length ? initial : 0, false);
}());
