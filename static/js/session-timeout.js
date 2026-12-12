// session-timeout-dialog (DESIGN.md › Feedback).
// El servidor cierra la sesión tras SESSION_COOKIE_AGE segundos sin peticiones (30 min).
// - Escribir, hacer clic o desplazarse cuenta como actividad: renueva la sesión en silencio
//   (como mucho una vez cada 5 minutos), así una nota larga no se pierde.
// - Sin actividad, 2 minutos antes del cierre aparece el aviso con cuenta regresiva.
// - El último contacto con el servidor se comparte entre pestañas con localStorage.
document.addEventListener('DOMContentLoaded', () => {
    const dialog = document.querySelector('[data-session-dialog]');
    if (!dialog || typeof dialog.showModal !== 'function') return;

    const totalMs = Number(dialog.dataset.sessionSeconds) * 1000;
    if (!totalMs) return;
    const WARN_MS = 2 * 60 * 1000;
    const RENEW_EVERY_MS = 5 * 60 * 1000;
    const KEY = 'sf-session-last-contact';
    const countdown = dialog.querySelector('[data-session-countdown]');
    const continueBtn = dialog.querySelector('[data-session-continue]');
    const csrf = document.querySelector('input[name="csrfmiddlewaretoken"]')?.value || '';
    let pending = null;

    const readContact = () => Number(localStorage.getItem(KEY)) || 0;
    const markContact = () => {
        try { localStorage.setItem(KEY, String(Date.now())); } catch (e) { /* modo privado */ }
    };
    // Cargar esta página ya fue una petición: renovó la sesión.
    markContact();
    let localContact = Date.now();
    const lastContact = () => Math.max(readContact(), localContact);

    const expire = () => {
        window.location.assign(dialog.dataset.expiredUrl);
    };

    const keepAlive = () => {
        if (pending) return pending;
        pending = fetch(dialog.dataset.keepaliveUrl, {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'X-CSRFToken': csrf },
        }).then((response) => {
            if (response.status === 401 || response.status === 403) {
                expire();
                return false;
            }
            if (response.ok) {
                localContact = Date.now();
                markContact();
            }
            return response.ok;
        }).catch(() => false).finally(() => { pending = null; });
        return pending;
    };

    const onActivity = () => {
        if (dialog.open) return; // en el aviso hay que elegir explícitamente
        if (Date.now() - lastContact() > RENEW_EVERY_MS) keepAlive();
    };
    ['keydown', 'pointerdown', 'input', 'wheel', 'touchstart'].forEach((type) => {
        document.addEventListener(type, onActivity, { passive: true, capture: true });
    });

    const format = (ms) => {
        const seconds = Math.max(0, Math.ceil(ms / 1000));
        return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
    };

    const tick = () => {
        const remaining = lastContact() + totalMs - Date.now();
        if (remaining <= 0) {
            expire();
            return;
        }
        if (remaining <= WARN_MS) {
            countdown.textContent = format(remaining);
            if (!dialog.open) {
                dialog.showModal();
                continueBtn?.focus();
            }
        } else if (dialog.open) {
            dialog.close(); // otra pestaña renovó la sesión
        }
    };

    const resume = () => {
        keepAlive().then((ok) => { if (ok && dialog.open) dialog.close(); });
    };
    continueBtn?.addEventListener('click', resume);
    // Escape equivale a "Seguir trabajando": quien pulsa una tecla está presente.
    dialog.addEventListener('cancel', (event) => {
        event.preventDefault();
        resume();
    });

    setInterval(tick, 1000);
});
