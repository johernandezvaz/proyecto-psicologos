// Editor de notas: borrador automático, aviso de cambios sin guardar, dictado con
// consentimiento y vista previa del adjunto. Sin JavaScript la nota se escribe y guarda igual.
(() => {
    const form = document.querySelector('[data-note-editor]');
    if (!form) return;

    const textarea = form.querySelector('textarea');
    const summary = document.querySelector('[data-error-summary]');
    if (summary) summary.focus();

    const timeNow = () => new Date().toLocaleTimeString('es-MX', { hour: '2-digit', minute: '2-digit' });

    // ---------- Borrador ----------
    // sessionStorage y no localStorage: el borrador sobrevive a una recarga o a un clic
    // accidental, pero se borra al cerrar la pestaña. Así no queda texto clínico en un equipo compartido.
    const draftKey = form.dataset.draftKey;
    const status = form.querySelector('[data-draft-status]');
    const banner = form.querySelector('[data-draft-banner]');
    const initialValue = textarea.value;
    let dirty = false;
    let submitting = false;

    const readDraft = () => {
        try { return JSON.parse(sessionStorage.getItem(draftKey) || 'null'); } catch { return null; }
    };
    const clearDraft = () => { try { sessionStorage.removeItem(draftKey); } catch { /* sin almacenamiento */ } };

    let saveTimer;
    const saveDraft = () => {
        clearTimeout(saveTimer);
        saveTimer = setTimeout(() => {
            try {
                const time = timeNow();
                sessionStorage.setItem(draftKey, JSON.stringify({ text: textarea.value, time }));
                status.textContent = `Borrador guardado · ${time}`;
            } catch {
                status.textContent = '';
            }
        }, 800);
    };

    const markDirty = () => {
        dirty = textarea.value !== initialValue;
        saveDraft();
    };
    textarea.addEventListener('input', markDirty);

    const draft = readDraft();
    if (draft && draft.text && draft.text !== textarea.value) {
        banner.querySelector('[data-draft-time]').textContent = draft.time;
        banner.hidden = false;
        banner.querySelector('[data-draft-restore]').addEventListener('click', () => {
            textarea.value = draft.text;
            banner.hidden = true;
            markDirty();
            textarea.focus();
        });
        banner.querySelector('[data-draft-discard]').addEventListener('click', () => {
            clearDraft();
            banner.hidden = true;
            textarea.focus();
        });
    }

    window.addEventListener('beforeunload', (event) => {
        if (dirty && !submitting) {
            event.preventDefault();
            event.returnValue = '';
        }
    });

    form.addEventListener('submit', () => {
        submitting = true;
        clearDraft();
        const button = form.querySelector('button[type="submit"]');
        button.disabled = true;
        button.textContent = button.dataset.savingLabel || button.textContent;
    });

    // ---------- Dictado ----------
    const toggle = form.querySelector('[data-dictation-toggle]');
    const label = form.querySelector('[data-dictation-label]');
    const help = form.querySelector('[data-dictation-help]');
    const dialog = document.querySelector('[data-dictation-dialog]');
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    // El consentimiento vive en la cuenta (servidor), no en el navegador. Se borra la clave vieja.
    let consented = form.hasAttribute('data-dictation-consented');
    try { localStorage.removeItem('sf-dictation-consent'); } catch (error) { /* almacenamiento bloqueado */ }
    const saveConsent = () => fetch(form.dataset.dictationConsentUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'X-CSRFToken': form.querySelector('input[name="csrfmiddlewaretoken"]').value },
    });

    toggle.hidden = false;

    if (!Recognition || !dialog?.showModal) {
        toggle.disabled = true;
        help.textContent = 'Tu navegador no permite dictar. Prueba con Chrome o Edge, o usa el dictado de tu teclado.';
        help.hidden = false;
    } else {
        let recognition = null;
        let listening = false;

        const setListening = (value) => {
            listening = value;
            toggle.setAttribute('aria-pressed', String(value));
            label.textContent = value ? 'Detener dictado' : 'Dictar';
            textarea.classList.toggle('is-dictating', value);
        };

        const showError = (message) => {
            help.textContent = message;
            help.hidden = false;
        };

        const start = () => {
            recognition = new Recognition();
            recognition.lang = 'es-MX';
            recognition.continuous = true;
            recognition.interimResults = false;

            recognition.addEventListener('result', (event) => {
                let text = '';
                for (let i = event.resultIndex; i < event.results.length; i += 1) {
                    if (event.results[i].isFinal) text += event.results[i][0].transcript;
                }
                text = text.trim();
                if (!text) return;
                const separator = textarea.value && !/\s$/.test(textarea.value) ? ' ' : '';
                textarea.value += separator + text;
                markDirty();
            });
            recognition.addEventListener('error', (event) => {
                const messages = {
                    'not-allowed': 'No hay permiso para usar el micrófono. Actívalo en la configuración del navegador.',
                    'service-not-allowed': 'No hay permiso para usar el micrófono. Actívalo en la configuración del navegador.',
                    'no-speech': 'No se escuchó nada. Vuelve a intentarlo.',
                    'network': 'Se perdió la conexión con el servicio de dictado. Tu texto sigue aquí.',
                    'audio-capture': 'No se encontró un micrófono.',
                };
                showError(messages[event.error] || 'El dictado se detuvo por un error. Tu texto sigue aquí.');
            });
            recognition.addEventListener('end', () => setListening(false));

            help.hidden = true;
            recognition.start();
            setListening(true);
            textarea.focus();
        };

        toggle.addEventListener('click', () => {
            if (listening) {
                recognition?.stop();
                setListening(false);
                return;
            }
            if (consented) {
                start();
                return;
            }
            dialog.returnValue = '';
            dialog.showModal();
        });

        dialog.addEventListener('close', () => {
            if (dialog.returnValue === 'accept') {
                // Se dicta aunque falle el guardado; en ese caso se volverá a preguntar la próxima vez.
                consented = true;
                saveConsent().catch(() => {});
                start();
            } else {
                toggle.focus();
            }
        });
    }

    // ---------- Adjunto: miniatura local antes de subir ----------
    const fileInput = form.querySelector('[data-attachment] input[type="file"]');
    const preview = form.querySelector('[data-attachment-preview]');
    fileInput?.addEventListener('change', () => {
        const file = fileInput.files?.[0];
        if (!file || !file.type.startsWith('image/')) return;
        const img = document.createElement('img');
        img.alt = 'Vista previa de la imagen adjunta';
        img.src = URL.createObjectURL(file);
        img.addEventListener('load', () => URL.revokeObjectURL(img.src), { once: true });
        preview.replaceChildren(img);
    });
})();
