// Formulario de paciente. Todo funciona sin JavaScript salvo agregar familiares;
// esto solo mejora la experiencia (DESIGN.md › progressive enhancement).
(() => {
    const form = document.querySelector('[data-patient-form]');
    if (!form) return;

    // Resumen de errores: recibe el foco para que el lector de pantalla lo anuncie.
    const summary = document.querySelector('[data-error-summary]');
    if (summary) summary.focus();

    // ---------- photo-field: vista previa local, sin subir nada aún ----------
    const photoField = form.querySelector('[data-photo-field]');
    if (photoField) {
        const input = photoField.querySelector('input[type="file"]');
        const preview = photoField.querySelector('[data-photo-preview]');
        input?.addEventListener('change', () => {
            const file = input.files?.[0];
            if (!file || !file.type.startsWith('image/')) return;
            const img = document.createElement('img');
            img.className = 'photo-field__img';
            img.alt = '';
            img.src = URL.createObjectURL(file);
            img.addEventListener('load', () => URL.revokeObjectURL(img.src), { once: true });
            preview.replaceChildren(img);
        });
    }

    // ---------- Formsets de familiares: agregar, quitar y deshacer uno por uno ----------
    form.querySelectorAll('[data-formset]').forEach((section) => {
        const prefix = section.dataset.formset;
        const list = section.querySelector('[data-formset-list]');
        const template = section.querySelector('[data-formset-template]');
        const empty = section.querySelector('[data-formset-empty]');
        const total = section.querySelector(`input[name="${prefix}-TOTAL_FORMS"]`);

        const refreshEmpty = () => {
            const visible = list.querySelectorAll('[data-formset-row]:not([data-deleted]):not([hidden])').length;
            empty.hidden = visible > 0;
        };

        // Primer campo editable de la fila (no el checkbox DELETE oculto).
        const firstField = (row) => row.querySelector('.member-row__fields input:not([type="hidden"]), .member-row__fields textarea, .member-row__fields select');

        const setDeleted = (row, deleted) => {
            const checkbox = row.querySelector('input[name$="-DELETE"]');
            if (checkbox) checkbox.checked = deleted;
            row.toggleAttribute('data-deleted', deleted);
            refreshEmpty();
        };

        section.querySelector('[data-formset-add]').addEventListener('click', () => {
            const index = Number(total.value);
            const html = template.innerHTML.replaceAll('__prefix__', String(index));
            list.insertAdjacentHTML('beforeend', html);
            total.value = String(index + 1);
            const row = list.lastElementChild;
            row.querySelector('[data-formset-remove]').hidden = false;
            refreshEmpty();
            firstField(row)?.focus();
        });

        list.addEventListener('click', (event) => {
            const row = event.target.closest('[data-formset-row]');
            if (!row) return;

            if (event.target.closest('[data-formset-remove]')) {
                // Un registro nuevo que aún no se guarda se quita sin más; uno guardado se marca y se puede deshacer.
                const isSaved = Boolean(row.querySelector('input[name$="-id"]')?.value);
                if (isSaved) {
                    setDeleted(row, true);
                    row.querySelector('[data-formset-undo]').focus();
                } else {
                    // Vaciar campos y marcar DELETE: el formset lo ignora y los índices no cambian.
                    row.querySelectorAll('.member-row__fields input:not([type="hidden"]), .member-row__fields textarea, .member-row__fields select')
                        .forEach((field) => { field.value = ''; });
                    setDeleted(row, true);
                    row.hidden = true;
                    section.querySelector('[data-formset-add]').focus();
                }
            }

            if (event.target.closest('[data-formset-undo]')) {
                setDeleted(row, false);
                firstField(row)?.focus();
            }
        });

        list.querySelectorAll('[data-formset-row][data-deleted]').forEach((row) => setDeleted(row, true));
        // La fila vacía que manda el servidor (para quien no tiene JavaScript) se oculta: aquí se usa «Agregar».
        // Se queda en el formulario vacía, así que el formset la ignora y los índices no cambian.
        list.querySelectorAll('[data-formset-row][data-formset-blank]').forEach((row) => { row.hidden = true; });
        section.querySelector('[data-formset-add]').hidden = false;
        section.querySelectorAll('[data-formset-remove]').forEach((button) => { button.hidden = false; });
        section.querySelectorAll('[data-formset-delete-label]').forEach((label) => { label.hidden = true; });
        refreshEmpty();
    });

    // ---------- Evitar doble envío ----------
    form.addEventListener('submit', () => {
        const button = form.querySelector('button[type="submit"]');
        if (!button) return;
        button.disabled = true;
        button.textContent = button.dataset.savingLabel || button.textContent;
    });
})();
