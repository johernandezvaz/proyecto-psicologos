// Editor de notas: borrador automático, aviso de cambios sin guardar, dictado con
// consentimiento, vista previa del adjunto y lectura de su texto (OCR en el navegador). Sin JavaScript la nota se escribe y guarda igual.
(() => {
    const form = document.querySelector('[data-note-editor]');
    if (!form) return;

    const textarea = form.querySelector('textarea[name="content"]');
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

    form.addEventListener('submit', (event) => {
        if (!transcriptionReady()) {
            event.preventDefault();
            return;
        }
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

    // ---------- Adjunto: vista previa local antes de subir ----------
    const attachment = form.querySelector('[data-attachment]');
    const part = (name) => form.querySelector(`[data-${name}]`);
    const fileInput = attachment.querySelector('input[type="file"]');
    const preview = part('attachment-preview');
    const page = form.closest('.page--note');

    // ---------- Texto de la imagen (OCR) ----------
    // Tesseract corre en este navegador, con archivos del propio sitio: la imagen no va a ningún tercero.
    // Solo se descarga y se ejecuta cuando el psicólogo lo pide.
    const ocrButton = part('ocr-start');
    const ocrLabel = part('ocr-label');
    const ocrStatus = part('ocr-status');
    const ocrWarning = part('ocr-warning');
    const ocrReview = part('ocr-review');
    const ocrReviewed = part('ocr-reviewed');
    const ocrError = part('ocr-error');
    const OCR_MAX_SIDE = 2400;
    const OCR_LOW_CONFIDENCE = 70;
    let ocrRun = 0;          // cada lectura tiene su número: si cambia, el resultado viejo se ignora
    let ocrReading = false;
    let ocrWorker = null;
    let ocrResult = '';      // último texto leído, para cambiarlo por el nuevo sin tocar lo escrito a mano

    const setOcrError = (message) => {
        ocrError.hidden = !message;
        part('ocr-error-text').textContent = message;
    };

    const setReading = (value) => {
        ocrReading = value;
        ocrLabel.textContent = value ? 'Cancelar lectura' : 'Leer texto de la imagen';
    };

    const stopReading = () => {
        ocrRun += 1;
        ocrWorker?.terminate();
        ocrWorker = null;
        setReading(false);
        ocrStatus.textContent = '';
    };

    const clearReview = () => {
        ocrWarning.hidden = true;
        ocrReview.hidden = true;
        ocrReviewed.checked = false;
        setOcrError('');
    };

    // ¿Se puede guardar? No mientras se lee ni con un texto leído sin revisar.
    function transcriptionReady() {
        if (ocrReading) {
            setOcrError('Espera a que termine la lectura o cancélala.');
            ocrButton.focus();
            return false;
        }
        if (!ocrReview.hidden && !ocrReviewed.checked && textarea.value.trim()) {
            setOcrError('Antes de guardar, lee el texto y marca esta casilla.');
            ocrReviewed.focus();
            return false;
        }
        return true;
    }

    const loadTesseract = () => new Promise((resolve, reject) => {
        if (window.Tesseract) {
            resolve(window.Tesseract);
            return;
        }
        const script = document.createElement('script');
        script.src = `${attachment.dataset.ocrBase}tesseract.min.js`;
        script.addEventListener('load', () => resolve(window.Tesseract));
        script.addEventListener('error', () => {
            script.remove();
            reject(new Error('tesseract'));
        });
        document.head.append(script);
    });

    // Aplica la orientación de la foto y limita su tamaño: más rápido y sin agotar la memoria del celular.
    const toCanvas = async (file) => {
        const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
        const scale = Math.min(1, OCR_MAX_SIDE / Math.max(bitmap.width, bitmap.height));
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(bitmap.width * scale);
        canvas.height = Math.round(bitmap.height * scale);
        const context = canvas.getContext('2d');
        context.fillStyle = '#fff'; // un PNG transparente se leería sobre negro
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        bitmap.close();
        return canvas;
    };

    // Quita el texto leído solo si sigue intacto al final; si ya se corrigió, es del psicólogo y se queda.
    const removeOcrResult = () => {
        if (ocrResult && textarea.value.endsWith(ocrResult)) {
            textarea.value = textarea.value.slice(0, -ocrResult.length).trimEnd();
        }
        ocrResult = '';
    };

    const showResult = (text, confidence) => {
        if (!text) {
            ocrStatus.textContent = 'No se encontró texto en la imagen. Puedes escribir la nota tú.';
            return;
        }
        removeOcrResult(); // leer dos veces la misma imagen no duplica el texto
        const current = textarea.value.trimEnd();
        textarea.value = current ? `${current}\n\n${text}` : text;
        ocrResult = text;
        ocrStatus.textContent = 'Lectura terminada.';
        part('ocr-warning-detail').textContent = confidence < OCR_LOW_CONFIDENCE
            ? 'La lectura salió con poca certeza y seguramente tiene errores. La letra manuscrita puede leerse mal: compárala con la imagen y corrige.'
            : 'La letra manuscrita puede leerse mal: compárala con la imagen y corrige.';
        ocrWarning.hidden = false;
        ocrReview.hidden = false;
        ocrReviewed.checked = false;
        markDirty();
        textarea.focus();
    };

    const readText = async (file) => {
        clearReview();
        ocrRun += 1;
        const run = ocrRun;
        setReading(true);
        ocrStatus.textContent = 'Preparando la lectura…';
        const base = new URL(attachment.dataset.ocrBase, window.location.href).href;
        try {
            const [tesseract, canvas] = await Promise.all([loadTesseract(), toCanvas(file)]);
            if (run !== ocrRun) return;
            const worker = await tesseract.createWorker('spa', 1, {
                workerPath: `${base}worker.min.js`,
                corePath: `${base}tesseract-core-simd-lstm.wasm.js`,
                langPath: `${base}lang`,
                workerBlobURL: false, // la CSP del sitio no admite workers blob:
                cacheMethod: 'none',
                logger: ({ status: step, progress }) => {
                    if (run === ocrRun && step === 'recognizing text') {
                        ocrStatus.textContent = `Leyendo… ${Math.round(progress * 100)}%`;
                    }
                },
                errorHandler: () => {},
            });
            if (run !== ocrRun) {
                worker.terminate();
                return;
            }
            ocrWorker = worker;
            const { data } = await worker.recognize(canvas);
            if (run !== ocrRun) return;
            stopReading();
            showResult(data.text.trim(), data.confidence);
        } catch {
            if (run !== ocrRun) return;
            stopReading();
            setOcrError('No se pudo leer la imagen en este navegador. Puedes escribir la nota tú.');
        }
    };

    ocrButton.addEventListener('click', () => {
        if (ocrReading) {
            stopReading();
            setOcrError('');
            return;
        }
        const file = fileInput.files?.[0];
        if (file) readText(file);
    });
    ocrReviewed.addEventListener('change', () => setOcrError(''));

    const canRead = 'WebAssembly' in window && 'Worker' in window && 'createImageBitmap' in window;
    fileInput.addEventListener('change', () => {
        const file = fileInput.files?.[0];
        if (!file || !file.type.startsWith('image/')) {
            ocrButton.hidden = true;
            part('ocr-help').hidden = true;
            return;
        }
        // El texto leído de la imagen anterior ya no corresponde.
        stopReading();
        clearReview();
        removeOcrResult();
        markDirty();
        const img = document.createElement('img');
        img.alt = 'Vista previa de la imagen adjunta';
        img.src = URL.createObjectURL(file);
        img.addEventListener('load', () => URL.revokeObjectURL(img.src), { once: true });
        preview.replaceChildren(img);
        preview.hidden = false;
        page.classList.add('page--note-wide');
        part('attachment-label').textContent = 'Cambiar imagen';
        ocrButton.hidden = !canRead;
        part('ocr-help').hidden = !canRead;
    });
})();
