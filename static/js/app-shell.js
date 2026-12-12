// Layout de la app: drawer del sidebar en móvil y avisos (flash) que se cierran solos.
document.addEventListener('DOMContentLoaded', () => {
    const sidebar = document.getElementById('sidebar');
    const toggle = document.getElementById('navToggle');
    const closeBtn = document.getElementById('navClose');
    const scrim = document.getElementById('sidebarScrim');

    if (sidebar && toggle) {
        const setOpen = (open) => {
            sidebar.classList.toggle('is-open', open);
            document.body.classList.toggle('nav-open', open);
            toggle.setAttribute('aria-expanded', String(open));
            if (scrim) scrim.hidden = !open;
            if (open) {
                // Espera a que el drawer sea visible: un elemento oculto no puede recibir el foco.
                setTimeout(() => sidebar.querySelector('.nav-item')?.focus(), 220);
            } else {
                toggle.focus();
            }
        };
        toggle.addEventListener('click', () => setOpen(true));
        closeBtn?.addEventListener('click', () => setOpen(false));
        scrim?.addEventListener('click', () => setOpen(false));
        document.addEventListener('keydown', (event) => {
            if (event.key === 'Escape' && sidebar.classList.contains('is-open')) setOpen(false);
        });
    }

    // Avisos: botón de cerrar y autocierre de los de éxito (6 s).
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    document.querySelectorAll('.flash').forEach((flash) => {
        const dismiss = () => flash.remove();
        flash.querySelector('[data-dismiss]')?.addEventListener('click', dismiss);
        if (flash.hasAttribute('data-autodismiss')) {
            setTimeout(() => {
                if (reduceMotion) return dismiss();
                flash.classList.add('is-leaving');
                flash.addEventListener('transitionend', dismiss, { once: true });
            }, 6000);
        }
    });
});
