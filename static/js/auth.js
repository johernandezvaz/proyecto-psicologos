// Acceso: botón "Mostrar" en contraseñas, foco en el resumen de errores y evitar doble envío.
(() => {
    const summary = document.querySelector('[data-error-summary]');
    if (summary) summary.focus();

    document.querySelectorAll('.field--password input[type="password"]').forEach((input) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn btn-text password-toggle';
        button.textContent = 'Mostrar';
        button.setAttribute('aria-controls', input.id);
        button.setAttribute('aria-pressed', 'false');
        button.addEventListener('click', () => {
            const show = input.type === 'password';
            input.type = show ? 'text' : 'password';
            button.textContent = show ? 'Ocultar' : 'Mostrar';
            button.setAttribute('aria-pressed', String(show));
        });
        const wrapper = document.createElement('div');
        wrapper.className = 'password-input';
        input.replaceWith(wrapper);
        wrapper.append(input, button);
    });

    document.querySelectorAll('[data-auth-form]').forEach((form) => {
        form.addEventListener('submit', () => {
            // Descargas (PDF): la página no cambia; se limpia la contraseña y el botón sigue activo.
            if (form.hasAttribute('data-download')) {
                const password = form.querySelector('input[name="password"]');
                window.setTimeout(() => { if (password) password.value = ''; }, 1000);
                return;
            }
            const button = form.querySelector('button[type="submit"]');
            button.disabled = true;
            button.textContent = button.dataset.savingLabel || button.textContent;
        });
    });
})();
