# Análisis del sistema existente — SigmundFiles

> **Marca:** desde el 2026-12-18 el producto se llama **FreudNote** (antes SigmundFiles). Los nombres internos no cambian: paquete `sigmundfiles/`, carpeta de Cloudinary y subdominio `sigmundfiles.onrender.com`.

> Fecha: 2026-12-14 · Rama `main`, commit `ca3a587` ("Agregar SEO").
> Alcance: análisis **solo lectura**, rehecho desde cero sobre el código actual. No se ejecutó el sistema, ni las pruebas, ni migraciones, ni instalaciones, ni se consultó ninguna base de datos o servicio externo.
> Sustituye por completo a la versión anterior de este documento (basada en `d8cfb1a`). Desde entonces el repositorio sumó correo transaccional, recuperación de contraseña, verificación en dos pasos, baja de pacientes, exportación a PDF, historial de cambios visible, bitácora de accesos y una app de SEO.
>
> Convención: lo que no lleva marca se verificó leyendo el código. **(inferido)** = deducción no comprobada ejecutando. **(no determinable)** = no se puede saber con los archivos disponibles.

---

## 1. Resumen ejecutivo

- **SigmundFiles** es una aplicación web Django para **psicólogos en consulta privada en México** (`es-mx`, `America/Mexico_City`, cédula profesional).
- Cada psicólogo es un usuario (correo + cédula) y **solo ve a sus propios pacientes**. La regla está centralizada en `patients/permissions.py` y cubierta por pruebas.
- Por paciente lleva un **expediente**: datos personales y foto, **historial médico de 9 preguntas** (Nunca / Pasado / Presente), familia (padres o tutores, hermanos, personas del hogar) y **notas de sesión**.
- Las notas se escriben o se **dictan por voz** (Web Speech API, con consentimiento), guardan un borrador en la pestaña, admiten una imagen y **se archivan en lugar de borrarse**.
- Los pacientes se **dan de baja** (archivan) y se restauran. El expediente se puede **exportar a PDF** (pide la contraseña cada vez) y muestra un **historial de cambios** legible.
- Seguridad de cuenta: límite de intentos (django-axes), 2FA opcional con TOTP y códigos de recuperación, recuperación de contraseña por correo y cierre de sesión a los 30 minutos sin actividad.
- Las imágenes se guardan en **Cloudinary como recursos privados** con URLs firmadas que caducan. Se despliega en **Render** con Docker y **PostgreSQL**.
- Propósito de negocio (inferido): sustituir el expediente en papel, reducir el tiempo de captura entre sesiones y cumplir la conservación de expedientes (la NOM-004 se cita en el código).
- Estado: rediseño reciente, coherente y cuidado (accesibilidad, privacidad, 220 pruebas, CI). Huecos: bitácora sin pantalla y con puntos sin registrar, PDF incompleto, sin aviso de privacidad, sin agenda, sin roles ni consultorios compartidos.

## 2. Stack tecnológico

| Capa | Tecnología | Versión (fuente) | Notas |
|---|---|---|---|
| Lenguaje | Python | 3.12 (`Dockerfile` `python:3.12-slim`, CI, `pyproject.toml` `py312`) | |
| Framework web | Django | 5.2.20 LTS (`requirements.txt`) | Soporte hasta abril de 2028 según el comentario del archivo |
| Auditoría | django-simple-history | 3.13.0 | Psychologist (sin contraseña ni último acceso), Patient, Parent, Sibling, HouseholdMember, MedicalHistory, Note |
| Límite de intentos | django-axes | 9.1.0 | 5 fallos por IP o por correo → 15 min de bloqueo |
| 2FA | django-otp (TOTP) + segno (QR en SVG) | 1.8.1 / 1.6.6 | Opcional por usuario |
| CSP | django-csp | 4.0 | Política estricta, sin JS ni CSS en línea (con nonce solo para el JSON-LD) |
| PDF | WeasyPrint | 70.0 | Necesita Pango/HarfBuzz (instalados en el `Dockerfile`) |
| Imágenes | Pillow | 13.0.0 | Limpieza de EXIF y redimensionado en `patients/images.py` |
| Almacenamiento | cloudinary (SDK) | 1.48.0 | Storage propio `sigmundfiles/media_storage.py` |
| Configuración | python-dotenv, dj-database-url | 1.2.4 / 3.1.2 | `.env` en desarrollo, variables de entorno en producción |
| Base de datos | PostgreSQL vía `psycopg[binary]` | 3.3.10 | Cualquier motor por `DATABASE_URL` (acepta `sqlite:///`). Las pruebas usan SQLite en memoria |
| Estáticos | WhiteNoise | 6.12.0 | Manifest + compresión con un storage "tolerante" (`sigmundfiles/storage.py`) |
| Servidor | Gunicorn | 27.0.1 | Logger que oculta tokens de recuperación (`gunicorn.conf.py`) |
| Frontend | Plantillas Django + CSS propio con tokens + JS vanilla | `static/` | Sin build. Fuentes Inter y Newsreader autoalojadas |
| Navegador | Web Speech API (`es-MX`) | `static/js/patients/note-editor.js` | El audio lo procesa Google (Chrome) o Microsoft (Edge) |
| Calidad | ruff, pip-audit, gitleaks, `makemigrations --check` | `.github/workflows/ci.yml` | 4 jobs en GitHub Actions |
| Hosting | Docker + Render (Blueprint) | `Dockerfile`, `render.yaml` | Plan `starter`, región `oregon` (EE. UU.) |

Que esas versiones existan publicadas es **(no determinable)** sin red. El CI las instala y las audita con pip-audit, pero no hay resultados de CI en el repositorio.

## 3. Mapa de archivos

Leyenda: ✅ Esencial · ⚙️ Configuración / soporte · ❓ Posiblemente sin uso / muerto / duplicado

```
proyecto-psicologos/
├── manage.py                     ✅ CLI de Django
├── requirements.txt              ✅ Dependencias fijadas
├── Dockerfile                    ✅ Imagen de producción (Pango, collectstatic, usuario sin privilegios)
├── docker/entrypoint.sh          ✅ Aplica migraciones al arrancar (RUN_MIGRATIONS) y lanza Gunicorn
├── gunicorn.conf.py              ⚙️ Logger que oculta tokens de recuperación en el log de accesos
├── render.yaml                   ⚙️ Blueprint de Render (variables, health check /healthz)
├── .env.example                  ⚙️ Plantilla de variables (sin valores)
├── .gitignore / .dockerignore / .gitattributes   ⚙️
├── .gitleaks.toml                ⚙️ Reglas de gitleaks + excepción para la contraseña ficticia de pruebas
├── pyproject.toml                ⚙️ Solo configuración de ruff
├── .github/workflows/ci.yml      ⚙️ Pruebas, ruff, pip-audit, gitleaks
├── CLAUDE.md                     ❓ Vacío (0 bytes)
├── docs/
│   ├── ANALISIS_SISTEMA.md       ⚙️ Este documento
│   ├── SECURITY_CHECKLIST.md     ⚙️ Pasos manuales de seguridad y despliegue (rotar credenciales, VACUUM, etc.)
│   └── DOMINIO.md                ⚙️ Pasos para el dominio propio
├── design/DESIGN.md              ⚙️ Sistema de diseño (marca, tokens, componentes, reglas de privacidad en UI)
├── scripts/build_og_image.py     ⚙️ Genera static/img/brand/og-image.png (se ejecuta a mano)
│
├── sigmundfiles/                 ✅ Proyecto Django
│   ├── settings.py               ✅ Toda la configuración por variables de entorno; falla al arrancar si faltan las obligatorias
│   ├── urls.py                   ✅ '', seo, accounts/, patients/, admin/ (solo con ADMIN_ENABLED) y media (solo DEBUG)
│   ├── wsgi.py / asgi.py         ✅ / ⚙️ (Gunicorn usa wsgi)
│   ├── media_storage.py          ✅ Storage privado de Cloudinary (URLs firmadas, nombres aleatorios)
│   ├── storage.py                ✅ Storage de estáticos que no tumba la página si falta un archivo
│   ├── middleware.py             ✅ Cabecera Permissions-Policy (micrófono solo para el propio sitio)
│   ├── log_redaction.py          ⚙️ Expresión regular que oculta tokens de recuperación
│   └── tests*.py                 ⚙️ Pruebas de settings, cabeceras, limpieza y aislamiento
│
├── accounts/                     ✅ Psicólogos y seguridad de la cuenta
│   ├── models.py                 ✅ Psychologist (AUTH_USER_MODEL), PasswordResetRequest, RecoveryCode
│   ├── urls.py                   ✅ Login, 2FA, logout, keepalive, recuperación y cambio de contraseña, perfil, dashboard
│   ├── views/                    ✅ auth.py, two_factor.py, password_reset.py, profile.py (incluye Dashboard), landing.py
│   ├── forms/                    ✅ auth.py, profile.py, two_factor.py
│   ├── security.py               ✅ IP real tras proxy, bloqueo de axes, keepalive de sesión
│   ├── two_factor.py             ✅ Lógica TOTP y códigos de recuperación
│   ├── mail.py                   ✅ Envío de correos (hilo en segundo plano, sin datos clínicos, sin secretos en el log)
│   ├── context_processors.py     ✅ Sección activa del menú lateral
│   ├── apps.py                   ✅ Guarda last_login sin crear revisión en el historial
│   ├── management/commands/send_test_email.py   ⚙️ Prueba de SMTP
│   ├── migrations/0001–0004      ✅
│   ├── admin.py                  ⚙️ Vacío a propósito
│   ├── views/__init__.py         ❓ Exporta solo parte de las vistas; urls.py importa los módulos directamente
│   └── tests/                    ⚙️ 63 pruebas
│
├── patients/                     ✅ Expediente clínico
│   ├── models/                   ✅ patient.py, family.py, medical.py, notes.py, access.py (AccessLog)
│   ├── permissions.py            ✅ PsychologistScopedMixin: aislamiento entre psicólogos (404 para lo ajeno)
│   ├── views/patient.py          ✅ Lista, alta, expediente con pestañas, edición por secciones, baja, restauración, exportación
│   ├── views/notes.py            ✅ Crear, editar, archivar y restaurar notas
│   ├── forms/                    ✅ patient.py, medical.py, family.py (formsets), notes.py, base.py (accesibilidad, errores)
│   ├── constants.py              ✅ Las 9 preguntas del historial médico
│   ├── changes.py                ✅ Historial de cambios legible a partir de simple-history
│   ├── export.py                 ✅ PDF con WeasyPrint, sin acceso a red
│   ├── images.py                 ✅ Limpieza de imágenes (EXIF/GPS, tamaño, formato)
│   ├── media.py                  ✅ Borra archivos al borrar filas; lista huérfanos
│   ├── templatetags/patient_extras.py   ✅ Etiqueta de la escala y edad de familiares
│   ├── management/commands/
│   │   ├── cleanup_orphan_media.py      ⚙️ Lista o borra huérfanos en Cloudinary
│   │   └── delete_word_clouds.py        ❓ "Uso único" para limpiar la función ya eliminada; sobra una vez ejecutado
│   ├── migrations/0001–0007      ✅ (0004–0005 eliminan las nubes de palabras; 0007 crea triggers append-only en PostgreSQL)
│   ├── admin.py                  ⚙️ Vacío a propósito
│   └── tests/                    ⚙️ 95 pruebas + factories.py
│
├── seo/                          ⚙️ SEO de páginas públicas (no toca datos clínicos)
│   ├── middleware.py             ✅ /healthz (antes que todo), redirección a dominio canónico, X-Robots-Tag noindex
│   ├── indexing.py, sitemaps.py, views.py (robots.txt), structured_data.py, urls_absolute.py, templatetags/seo.py
│   └── tests/                    ⚙️ 42 pruebas
│
├── templates/
│   ├── base_landing / base_auth / base_dashboard / base_error.html   ✅ Layouts
│   ├── landing.html, 400/403/403_csrf/404/500.html                   ✅
│   ├── accounts/                 ✅ login, login_verify, register, dashboard, profile(_edit), password_*, two_factor_*
│   ├── patients/                 ✅ patient_list, patient_form, patient_detail, patient_archive, patient_export
│   │   ├── form/                 ✅ personal, medical, family, family_row
│   │   ├── record/               ✅ summary, personal, medical, family, notes, changes, scale_badge
│   │   ├── notes/                ✅ form, archive
│   │   └── export/record.html    ✅ Plantilla del PDF
│   ├── emails/                   ✅ Recuperación, 2FA activada/desactivada, correo de prueba (txt + html)
│   └── includes/                 ✅ field, error_summary, messages, icon, brand, seo, robots_meta…
│
└── static/
    ├── css/                      ✅ tokens.css, base, componentes, páginas, pdf/record.css
    ├── js/                       ✅ app-shell, auth, session-timeout, patients/patient-form, patients/note-editor
    ├── fonts/                    ✅ Inter y Newsreader (woff2) + licencias OFL
    ├── img/brand/, img/empty/, img/icons/   ✅ Logo, favicons, og-image, ilustración de estado vacío
    └── site.webmanifest          ⚙️
```

Ya **no** existen el código muerto ni los duplicados del sistema original: OCR, nubes de palabras, vista de debug, `models.py`/`views.py` duplicados, `json_tags` y `db.sqlite3` versionado. Todas las referencias a estáticos desde las plantillas apuntan a archivos existentes (verificado por script).

## 4. Arquitectura

Monolito Django con render en servidor, vistas basadas en clases y "mejora progresiva": todo funciona sin JavaScript salvo agregar familiares y el dictado. No hay API REST ni frontend separado.

```mermaid
flowchart LR
    subgraph Navegador
        UI[HTML + CSS propio]
        JS[JS vanilla<br/>menú, aviso de sesión,<br/>formsets, editor de notas]
        SR[Web Speech API<br/>dictado es-MX]
        SS[(sessionStorage<br/>borrador de nota)]
    end

    subgraph Render["Render (contenedor Docker)"]
        G[Gunicorn<br/>logger con tokens ocultos]
        subgraph MW[Middleware]
            H[/healthz/] --> CH[Dominio canónico] --> SEC[Security + CSP +<br/>Permissions-Policy] --> WN[WhiteNoise] --> NI[noindex] --> SESS[Sesión, CSRF, Auth,<br/>simple_history, Axes]
        end
        subgraph accounts
            AV[Login / 2FA / registro /<br/>recuperación / perfil / dashboard]
            AM[(Psychologist, RecoveryCode,<br/>PasswordResetRequest, TOTPDevice)]
            MAIL[accounts.mail<br/>hilo en segundo plano]
        end
        subgraph patients
            PERM[PsychologistScopedMixin]
            PV[Vistas de paciente y notas]
            SVC[changes · export · images · media]
            PM[(Patient, MedicalHistory, Parent, Sibling,<br/>HouseholdMember, Note, AccessLog + Historical*)]
        end
        SEO[seo: robots, sitemap, metadatos]
    end

    PG[(PostgreSQL<br/>DATABASE_URL)]
    CL[(Cloudinary<br/>imágenes privadas)]
    SMTP[(SMTP<br/>hoy Gmail)]
    SPEECH[(Google / Microsoft<br/>reconocimiento de voz)]

    UI --> G --> MW --> AV & PV & SEO
    JS -.-> UI
    SR -.texto.-> UI
    SR -. audio .-> SPEECH
    JS -.-> SS
    PV --> PERM --> PM
    PV --> SVC
    AV --> AM
    AV --> MAIL --> SMTP
    AM & PM --> PG
    SVC -- subir / URL firmada / borrar --> CL
    UI -- imagen con URL firmada --> CL
```

Puntos clave de comunicación:
- Todo es HTTP síncrono con formularios POST y redirecciones. La única llamada asíncrona del navegador es el `keepalive` de sesión.
- Los correos salen en un `threading.Thread` daemon (`EMAIL_ASYNC`) para no revelar por el tiempo de respuesta si una cuenta existe.
- Las imágenes las sube el servidor (firmado con la API secret) y el navegador las descarga directamente de Cloudinary con una URL firmada de corta vida (`CLOUDINARY_URL_TTL`, 300 s por defecto), que se cachea en memoria por proceso.
- El PDF se genera en memoria con WeasyPrint. Un `url_fetcher` solo permite leer archivos de `static/`.

## 5. Funcionalidades

| # | Función | Archivos | Entradas | Salidas | Reglas de negocio |
|---|---|---|---|---|---|
| F1 | Landing pública | `accounts/views/landing.py`, `templates/landing.html`, `seo/*` | — | Página de marketing con JSON-LD, Open Graph, sitemap, robots | Solo landing, login, registro y recuperación son indexables; el resto lleva `noindex`. Si hay sesión, el CTA lleva al dashboard |
| F2 | Registro | `accounts/views/auth.py:RegisterView`, `accounts/forms/auth.py` | Nombre, apellidos, correo, cédula, institución (opcional), contraseña ×2 | Cuenta creada y **sesión iniciada** de inmediato | Correo normalizado a minúsculas y único. Cédula única sin distinguir mayúsculas. `username = email`. Validadores de contraseña de Django. **Sin verificación de correo ni de cédula** |
| F3 | Inicio de sesión | `LoginView`, `LoginForm`, `accounts/security.py` | Correo, contraseña | Sesión o paso de 2FA | Correo sin distinguir mayúsculas. 5 fallos por IP o por correo → 15 min (HTTP 429, mismo mensaje exista o no la cuenta). La IP real se toma de `X-Forwarded-For` según `TRUSTED_PROXY_COUNT` |
| F4 | Segundo paso (2FA) | `accounts/views/two_factor.py:LoginVerifyView`, `accounts/two_factor.py` | Código TOTP de 6 dígitos o código de recuperación | Sesión iniciada | La contraseña correcta solo deja un "pendiente" de 5 min en la sesión. Cada código incorrecto cuenta en axes. Al usar un código de recuperación se avisa cuántos quedan |
| F5 | Activar / desactivar 2FA y regenerar códigos | `TwoFactorSetupView`, `TwoFactorDisableView`, `RecoveryCodesView` | Código de la app; contraseña | QR en SVG local; 10 códigos de 16 caracteres (se muestran una vez) | Solo se guarda el SHA-256 de los códigos. Desactivar o regenerar pide la contraseña (los fallos cuentan en axes). Se envía un correo de aviso al activar o desactivar |
| F6 | Recuperación de contraseña | `accounts/views/password_reset.py`, `ResetRequestForm`, `PasswordResetRequest` | Correo | Correo con enlace de un solo uso (1 h) | Misma página exista o no la cuenta. Máximo 3 solicitudes por correo y 10 por IP por hora. Solo se guarda un HMAC del correo. La nueva contraseña desbloquea axes y cierra las demás sesiones |
| F7 | Cambio de contraseña | `profile.py:PasswordChangeView` | Actual, nueva ×2 | Contraseña cambiada | Mantiene esta sesión y cierra las demás |
| F8 | Sesión por inactividad | `settings.SESSION_*`, `security.SessionKeepAliveView`, `static/js/session-timeout.js` | Actividad del usuario | Aviso 2 min antes del cierre | 30 min sin peticiones. Escribir renueva en silencio (como mucho cada 5 min). Se coordina entre pestañas con `localStorage` |
| F9 | Dashboard | `profile.py:DashboardView`, `accounts/dashboard.html` | — | Saludo, nº de pacientes, notas de 7 días, última nota, 6 pacientes recientes, 5 últimas notas | Solo pacientes y notas activos. Pacientes ordenados por la fecha de su última nota |
| F10 | Perfil | `ProfileView`, `ProfileEditView`, `ProfileEditForm` | Nombre, apellidos, correo, institución | Perfil actualizado | **La cédula no se puede editar.** El correo sigue siendo único y `username` lo acompaña |
| F11 | Lista y búsqueda de pacientes | `views/patient.py:PatientListView`, `patient_list.html` | `q` (texto), `archivados=1`, página | Lista paginada (24) | Ordena por apellido. Búsqueda por nombre y apellido sin acentos ni mayúsculas, hecha en Python sobre los nombres del psicólogo. Pacientes activos y archivados por separado |
| F12 | Alta de paciente | `PatientCreateView`, `PatientForm`, `patients/form/personal.html` | Foto, nombre, apellidos, nacimiento, género (obligatorios); teléfono, correo, dirección; "Más datos" opcionales | Paciente y redirección al expediente | Fecha no futura y menor de 120 años. Foto JPG/PNG/WebP ≤ 5 MB, sin metadatos y ≤ 2048 px. Historial y familia se capturan después |
| F13 | Expediente con pestañas | `PatientDetailView`, `patient_detail.html`, `record/*` | `seccion` = resumen / datos / historial / familia / notas / cambios | Vista de lectura | **Cada apertura registra un `AccessLog` (view).** El resumen muestra la última nota, los antecedentes "Presente" y el % de completitud (contacto, historial, familia), que invita pero no bloquea |
| F14 | Edición por secciones | `PatientUpdateView`, `MedicalHistoryForm`, `FAMILY_GROUPS` (formsets) | Sección datos, historial o familia | Solo se guarda la sección enviada | El historial se puede guardar a medias (no se crea si no hay ninguna respuesta). Los familiares se agregan, editan o quitan uno por uno; fecha opcional y no futura. Un paciente dado de baja no se puede editar |
| F15 | Historial de cambios | `patients/changes.py`, `record/changes.html` | Página | Lista "quién, cuándo, qué campo, antes → después" (20 por página) | Solo campos con etiqueta en español. Nunca rutas de archivo ni ids. Distingue alta, cambio, baja o archivo y restauración |
| F16 | Notas de sesión: crear y editar | `views/notes.py`, `NoteForm`, `notes/form.html`, `note-editor.js` | Fecha de sesión, duración (1–600 min), texto, imagen (≤ 8 MB) | Nota y redirección a la pestaña Notas | Fecha no futura y texto no vacío. Borrador en `sessionStorage` y aviso si hay cambios sin guardar. Dictado solo tras aceptar un aviso (se recuerda por navegador). Indica "Editada" si cambió más de 1 min después de crearse |
| F17 | Archivar y restaurar notas | `NoteArchiveView`, `NoteRestoreView` | Confirmación POST | `archived_at` | Las notas no se borran. Las archivadas se ven aparte. Archivar no cuenta como edición |
| F18 | Dar de baja y restaurar paciente | `PatientArchiveView`, `PatientRestoreView` | Motivo (opcional, ≤ 300) | `archived_at`, `archive_reason` | El paciente desaparece de la lista y la búsqueda y queda **de solo lectura**. Se cita la NOM-004 como motivo para no borrar |
| F19 | Exportar el expediente a PDF | `PatientExportView`, `patients/export.py`, `export/record.html`, `css/pdf/record.css` | Contraseña (cada vez) | PDF descargable `expediente-<id>-<fecha>.pdf` | Registra un `AccessLog` (export). El PDF se genera en memoria y no se guarda. Incluye datos, historial, familia y **solo notas activas**, **sin imágenes** |
| F20 | Bitácora de accesos | `patients/models/access.py`, migración 0007 | — | Filas append-only (usuario, paciente, acción, IP, fecha) | No se puede modificar ni borrar (excepción en Python y triggers en PostgreSQL). **Sin pantalla ni política de retención** |
| F21 | Mantenimiento | Comandos `send_test_email`, `cleanup_orphan_media`, `delete_word_clouds` | Argumentos CLI | Diagnóstico o limpieza | Los huérfanos de menos de 24 h se ignoran |
| F22 | Admin de Django | `sigmundfiles/urls.py` | — | — | Solo con `ADMIN_ENABLED=True`. No registra modelos |

## 6. Flujos principales

### 6.1 Registro, inicio de sesión y verificación en dos pasos

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant R as RegisterView
    participant L as LoginView
    participant AX as django-axes
    participant V as LoginVerifyView
    participant DB as PostgreSQL
    P->>R: POST nombre, correo, cédula, contraseña
    R->>DB: INSERT Psychologist (username = correo)
    R-->>P: Sesión iniciada → Dashboard
    Note over P,L: Más tarde, en otro dispositivo
    P->>L: POST correo + contraseña
    L->>AX: ¿IP o correo bloqueados?
    alt contraseña incorrecta
        AX->>DB: suma el fallo (5 → 15 min, HTTP 429)
        L-->>P: "El correo o la contraseña no son correctos"
    else correcta y 2FA activo
        L->>L: session.cycle_key() + pendiente (5 min)
        L-->>P: 302 → /accounts/login/verify/
        P->>V: código de 6 dígitos o de recuperación
        V->>DB: verifica TOTP o marca el código de recuperación como usado
        V-->>P: Sesión iniciada → next o Dashboard
    else correcta sin 2FA
        L-->>P: Sesión iniciada → Dashboard
    end
```

### 6.2 Alta de paciente y expediente progresivo

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant C as PatientCreateView
    participant IMG as images.sanitize_image
    participant CL as Cloudinary
    participant D as PatientDetailView
    participant U as PatientUpdateView
    participant DB as PostgreSQL
    P->>C: POST nombre, apellidos, nacimiento, género (+ foto opcional)
    C->>IMG: quita EXIF/GPS, ≤ 2048 px, recodifica
    IMG->>CL: upload privado con nombre aleatorio
    C->>DB: INSERT Patient (+ revisión histórica)
    C-->>P: 302 → expediente "Paciente agregado"
    P->>D: GET /patients/<id>/
    D->>DB: AccessLog(view)
    D-->>P: Resumen con "Expediente 25% completo. Falta: contacto, historial, familia"
    P->>U: POST ?seccion=historial (respuestas N/P/A, puede ir a medias)
    U->>DB: INSERT/UPDATE MedicalHistory
    P->>U: POST ?seccion=familia (3 formsets)
    U->>DB: transacción: alta, cambio o baja de cada familiar
    U-->>P: 302 → pestaña de la sección "Cambios guardados"
```

### 6.3 Nota de sesión con dictado e imagen

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant E as note-editor.js
    participant SP as Google / Microsoft (voz)
    participant N as NoteCreateView
    participant CL as Cloudinary
    participant DB as PostgreSQL
    P->>N: GET /patients/<id>/notes/create/
    N-->>P: Editor (fecha = hoy)
    P->>E: Escribe
    E->>E: borrador en sessionStorage cada 0.8 s
    P->>E: Clic "Dictar" (la primera vez, aviso de consentimiento)
    E->>SP: audio del micrófono
    SP-->>E: texto transcrito, se agrega al final
    P->>N: POST fecha, duración, texto, imagen
    N->>N: valida (fecha no futura, texto no vacío, imagen ≤ 8 MB y limpia)
    N->>CL: upload privado
    N->>DB: INSERT Note (+ revisión histórica)
    E->>E: borra el borrador
    N-->>P: 302 → ?seccion=notas "Nota guardada"
```

### 6.4 Baja del paciente y exportación a PDF

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant X as PatientExportView
    participant AX as django-axes
    participant W as WeasyPrint
    participant A as PatientArchiveView
    participant DB as PostgreSQL
    P->>X: GET /patients/<id>/export/
    X-->>P: Pide la contraseña
    P->>X: POST contraseña
    X->>AX: ¿bloqueado? ¿contraseña correcta? (el fallo cuenta)
    X->>W: HTML del expediente (solo puede leer static/)
    W-->>X: PDF en memoria (datos, historial, familia, notas activas)
    X->>DB: AccessLog(export)
    X-->>P: Descarga expediente-<id>-<fecha>.pdf
    P->>A: POST motivo de la baja
    A->>DB: UPDATE archived_at, archive_reason (revisión "Baja")
    A-->>P: 302 → lista "Se conserva en Ver archivados"
```

### 6.5 Recuperación de contraseña

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant R as PasswordResetView
    participant DB as PostgreSQL
    participant M as accounts.mail (hilo)
    participant S as SMTP
    participant C as PasswordResetConfirmView
    P->>R: POST correo
    R->>DB: ¿IP con 10 o más solicitudes en 1 h? → 429
    R->>DB: registra HMAC(correo) + IP; ¿3 o más del mismo correo? → no envía
    R->>M: si la cuenta existe y está activa: enlace /accounts/reset/<uid>/<token>/
    M->>S: correo (sin datos clínicos)
    R-->>P: Misma página en todos los casos
    P->>C: abre el enlace (1 h, un solo uso) y escribe la contraseña nueva
    C->>DB: guarda la contraseña y desbloquea axes para ese correo
    C-->>P: 302 → login "Cerramos las sesiones abiertas"
```

## 7. Modelo de datos

```mermaid
erDiagram
    PSYCHOLOGIST ||--o{ PATIENT : "patients (CASCADE)"
    PSYCHOLOGIST ||--o{ RECOVERY_CODE : recovery_codes
    PSYCHOLOGIST ||--o{ TOTP_DEVICE : "django-otp"
    PATIENT ||--o| MEDICAL_HISTORY : medical_history
    PATIENT ||--o{ PARENT : parents
    PATIENT ||--o{ SIBLING : siblings
    PATIENT ||--o{ HOUSEHOLD_MEMBER : household_members
    PATIENT ||--o{ NOTE : notes
    PATIENT ||--o{ ACCESS_LOG : "sin FK real"
    PSYCHOLOGIST ||--o{ ACCESS_LOG : "sin FK real"

    PSYCHOLOGIST {
        bigint id PK
        string email UK "USERNAME_FIELD, en minúsculas"
        string username UK "= email"
        string professional_license UK "cédula"
        string first_name
        string last_name
        string institution "opcional"
        string password "hash"
        datetime last_login
        datetime date_joined
        datetime updated_at
    }
    PATIENT {
        bigint id PK
        bigint psychologist_id FK
        image photo "Cloudinary privado"
        string first_name "obligatorio"
        string last_name "obligatorio"
        date birth_date "obligatorio"
        char gender "M F O, obligatorio"
        string phone
        string email
        text address
        string birthplace
        string education_level
        char marital_status "S C D V"
        string religion
        bool voluntary_assistance
        datetime archived_at "baja"
        string archive_reason
        datetime created_at
        datetime updated_at
    }
    MEDICAL_HISTORY {
        bigint id PK
        bigint patient_id FK "único"
        char asthma_allergies "N P A o vacío"
        char frequent_colds
        char epilepsy_seizures
        char febrile_seizures
        char manias
        char head_injuries
        char surgeries_hospitalizations
        char vision_problems
        char appetite_problems
    }
    PARENT {
        bigint id PK
        bigint patient_id FK
        string name
        date birth_date "opcional"
        string education_level
        string occupation
        text pathological_history
    }
    SIBLING {
        bigint id PK
        bigint patient_id FK
        string name
        date birth_date "opcional"
        string education_level
        bool has_addictions
        text pathological_history
    }
    HOUSEHOLD_MEMBER {
        bigint id PK
        bigint patient_id FK
        string name
        string relationship
        text medical_history
    }
    NOTE {
        bigint id PK
        bigint patient_id FK
        date session_date
        smallint duration_minutes "opcional"
        text content
        image image "Cloudinary privado"
        datetime archived_at
        datetime created_at
        datetime updated_at
    }
    ACCESS_LOG {
        bigint id PK
        bigint user_id "db_constraint=False"
        bigint patient_id "db_constraint=False"
        string action "view | export"
        ip ip_address
        datetime created_at
    }
    RECOVERY_CODE {
        bigint id PK
        bigint user_id FK
        string code_hash UK "SHA-256"
        datetime used_at
    }
    PASSWORD_RESET_REQUEST {
        bigint id PK
        string email_digest "HMAC-SHA256"
        ip ip_address
        datetime created_at
    }
    TOTP_DEVICE {
        int id PK
        bigint user_id FK
        bool confirmed
        string key "secreto TOTP"
    }
```

- **Tablas de historial** (`simple-history`): `Historical{Psychologist, Patient, MedicalHistory, Parent, Sibling, HouseholdMember, Note}`. Cada una guarda una copia por cambio con `history_user`, `history_date`, `history_type` y `history_change_reason`. La del psicólogo excluye `password` y `last_login`; la migración `accounts.0002` vació los valores antiguos.
- **Tablas de terceros**: django-axes (intentos y bloqueos), django-otp (`otp_totp_totpdevice`), sesiones, `contenttypes`, `auth` (permisos y grupos). Las columnas exactas de las tablas de axes son **(no determinable)** sin ver el paquete instalado.
- **Borrado**: no hay en la interfaz ninguna acción que borre pacientes ni notas, solo archivado. A nivel de modelo, borrar un `Psychologist` **borra en cascada** sus pacientes, familiares, historial y notas. El `AccessLog` sobrevive porque no tiene FK real.
- **Archivos**: al borrar una fila se borra su archivo en Cloudinary (`patients/media.py`, señal `post_delete` + `on_commit`). Las fotos o imágenes reemplazadas o quitadas quedan huérfanas hasta que `cleanup_orphan_media --delete` las borra, aunque el historial siga mencionándolas.
- **Origen y destino de los datos**:
  - Entrada: solo formularios web y el dictado del navegador. No hay importación (CSV/Excel) ni API.
  - Persistencia: PostgreSQL (`DATABASE_URL`) y Cloudinary (imágenes).
  - Salida: pantallas HTML, PDF descargable por paciente y correos de seguridad sin datos clínicos.
  - En el navegador: borrador de nota (`sessionStorage`), último contacto de sesión y consentimiento del dictado (`localStorage`).
- **Migraciones**: las iniciales (`0001`) se **regeneraron el 2026-12-12**. Una base creada con las migraciones de 2025 no puede migrarse tal cual a este esquema (inferido). Si existen datos reales de entonces, habría que trasladarlos a mano.
- **Datos actuales**: **(no determinable)**. No hay base local en el repositorio y no se consultó la de producción.

## 8. Interfaz de usuario

| Pantalla | URL | Qué se puede hacer | Navega a |
|---|---|---|---|
| Landing | `/` | Ver propuesta de valor y seguridad | Crear cuenta, Iniciar sesión, "Ir a mi consultorio" (con sesión) |
| Iniciar sesión | `/accounts/login/` | Correo y contraseña; "Mostrar" contraseña | 2FA, Registro, Recuperar contraseña |
| Código 2FA | `/accounts/login/verify/` | Escribir código TOTP o de recuperación | Dashboard |
| Registro | `/accounts/register/` | Crear cuenta | Dashboard (sesión iniciada) |
| Recuperar contraseña | `/accounts/password/reset/` → `…/sent/` → `/accounts/reset/<uid>/<token>/` | Pedir enlace y fijar contraseña nueva | Login |
| Inicio (dashboard) | `/accounts/` | Ver estadísticas, pacientes recientes y últimas notas; "Nuevo paciente" | Expediente, editor de nota, Lista |
| Pacientes | `/patients/` | Buscar, paginar, ver archivados, "Nuevo paciente" | Expediente, Alta |
| Nuevo paciente | `/patients/create/` | Alta mínima (4 obligatorios; "Más datos" plegado) | Expediente |
| Expediente | `/patients/<id>/?seccion=…` | 6 pestañas: Resumen, Datos personales, Historial médico, Familia, Notas, Historial de cambios. Acciones: Exportar PDF, Editar datos, Nueva nota, Dar de baja o Restaurar | Edición por sección, Notas, Exportar, Baja |
| Editar expediente | `/patients/<id>/edit/?seccion=datos\|historial\|familia` | Pestañas de edición; cada una se guarda por separado | Expediente |
| Nota (crear o editar) | `/patients/<id>/notes/create/`, `/patients/notes/<id>/edit/` | Fecha, duración, texto, dictado, borrador, imagen; Archivar (al editar) | Pestaña Notas |
| Archivar nota | `/patients/notes/<id>/archive/` | Confirmar (el foco empieza en Cancelar) | Pestaña Notas |
| Dar de baja | `/patients/<id>/archive/` | Motivo y confirmar | Lista |
| Exportar PDF | `/patients/<id>/export/` | Confirmar con contraseña y descargar | — (descarga) |
| Perfil | `/accounts/profile/` | Ver cuenta y estadísticas; 2FA; cambiar contraseña | Editar perfil, 2FA, Cambiar contraseña |
| Editar perfil / contraseña / 2FA | `/accounts/profile/edit/`, `…/password/`, `…/two-factor/…` | Formularios correspondientes | Perfil |
| Errores | 400, 403, 403 CSRF, 404, 500 | Mensaje y salida | Inicio |

Navegación global: menú lateral (cajón en móvil) con **Inicio**, **Pacientes**, **Perfil**, nombre y cédula del psicólogo y **Cerrar sesión** (solo POST). Hay *breadcrumbs* en todas las páginas internas, avisos flash que se cierran solos y un resumen de errores accesible arriba de cada formulario. Los títulos de pestaña nunca llevan el nombre del paciente ("Expediente · SigmundFiles").

## 9. Integraciones externas

| Integración | Dónde | Estado | Notas |
|---|---|---|---|
| **PostgreSQL** | `DATABASE_URL` | Activa (obligatoria) | El proveedor es **(no determinable)**. `conn_max_age=600` |
| **Cloudinary** | `sigmundfiles/media_storage.py` | Obligatoria con `DEBUG=False` | Recursos `private`, URL firmada de `api.cloudinary.com` / `res.cloudinary.com`, nombres UUID. Región por defecto EE. UU. (según `SECURITY_CHECKLIST.md`) |
| **SMTP (hoy Gmail)** | `accounts/mail.py`, variables `EMAIL_*` | Opcional: sin ella la app arranca pero no envía | Usos: recuperación de contraseña, aviso de 2FA activada o desactivada, correo de prueba. Gmail limita a unos 500 envíos al día |
| **Web Speech API** | `note-editor.js` | Opcional por usuario, con aviso | El audio sale a Google (Chrome) o Microsoft (Edge). La `Permissions-Policy` limita el micrófono al propio sitio |
| **Render** | `render.yaml`, `Dockerfile` | Hosting | Health check `/healthz`; `RENDER_EXTERNAL_HOSTNAME` se agrega solo a `ALLOWED_HOSTS` |
| **Buscadores** | `seo/*` | Pasiva | robots.txt, sitemap.xml, meta de verificación de Google y Bing (opcionales) |
| **GitHub Actions** | `.github/workflows/ci.yml` | CI | No usa secretos |
| Impresoras, pagos, hardware, otros sistemas clínicos | — | No existen | Imprimir solo a través del PDF descargado |

## 10. Configuración y despliegue

**Variables de entorno** (fuente: `settings.py`, `.env.example`, `render.yaml`):

| Variable | Obligatoria | Uso |
|---|---|---|
| `SECRET_KEY` | Sí (falla al arrancar) | Firma de Django y HMAC de las solicitudes de recuperación |
| `DATABASE_URL` | Sí (falla al arrancar) | Conexión a la base |
| `DEBUG` | No (por defecto `False`) | Con `False`: HTTPS forzado, cookies seguras, HSTS de 1 año, Cloudinary obligatorio |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | Sí con `DEBUG=False` | Sin ellas, en desarrollo se usa `MEDIA_ROOT`. La API key debe ser numérica (se valida) |
| `CLOUDINARY_FOLDER`, `CLOUDINARY_URL_TTL` | No | Carpeta (`sigmundfiles`) y vida de la URL firmada (300 s) |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | En producción fuera de Render | Con `DEBUG=True` y vacío: localhost |
| `SITE_URL` | Recomendada | Canonical, Open Graph, sitemap; debe empezar con `http(s)://` |
| `CANONICAL_HOST_REDIRECT`, `GOOGLE_SITE_VERIFICATION`, `BING_SITE_VERIFICATION` | No | Dominio propio y verificación de buscadores |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `EMAIL_BACKEND` | No (sin ellas no hay correo) | SMTP |
| `TRUSTED_PROXY_COUNT` | No (`1` en producción, `0` con DEBUG) | IP real para axes y límites |
| `ADMIN_ENABLED` | No (`False`) | Monta `/admin/` |
| `SECURE_HSTS_SECONDS`, `LOG_LEVEL`, `MEDIA_ROOT` | No | Ajustes |
| `WEB_CONCURRENCY`, `GUNICORN_TIMEOUT`, `PORT`, `RUN_MIGRATIONS` | No | Contenedor (2 workers, 120 s, 8000, `true`) |
| `BUILD_PHASE` | Solo en el `Dockerfile` | `collectstatic` sin secretos |

**Credenciales**: no hay credenciales vigentes en el código. Sí quedan en el **historial de git** (commits de 2025 `266681e` … `b026d79`, archivo `sigmundfiles/settings.py`) el usuario, el host y la contraseña de una base MySQL y una `SECRET_KEY` antigua. Deben considerarse comprometidas y rotarse o darse de baja; `docs/SECURITY_CHECKLIST.md` lo indica. Si ya se rotaron es **(no determinable)**. Según ese checklist, gitleaks no las detecta. No hay `.env` en la carpeta analizada.

**Puertos**: 8000 en el contenedor (`$PORT`). `/healthz` responde 200 sin base de datos.

**Instalación desde cero (inferido; no se ejecutó):**
1. Python 3.12 y, para el PDF, las librerías del sistema Pango y HarfBuzz (en Windows, el GTK runtime de WeasyPrint).
2. `pip install -r requirements.txt`.
3. Copiar `.env.example` a `.env` con `SECRET_KEY`, `DATABASE_URL=sqlite:///db.sqlite3` (o PostgreSQL) y `DEBUG=True`. Opcional: `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend`.
4. `python manage.py migrate` y `python manage.py runserver`.
5. Pruebas: `python manage.py test` (SQLite en memoria, sin red; no se ejecutaron en este análisis).
6. Producción: Render › New › Blueprint con `render.yaml`, completando las variables `sync: false`. El contenedor migra al arrancar. Quedan pasos manuales en `docs/SECURITY_CHECKLIST.md` (VACUUM, `delete_word_clouds`, revisar CSP con Cloudinary real, etc.).

## 11. Requisitos mínimos para funcionar

- **Archivos**:
  - `manage.py`, `requirements.txt`
  - `sigmundfiles/` completo (salvo `tests*.py`)
  - `accounts/`, `patients/` y `seo/`, cada uno con modelos, vistas, formularios, urls y migraciones. `seo` es necesaria porque `sigmundfiles/urls.py` y los middleware la importan.
  - `templates/` y `static/` (CSS, JS y fuentes; las fuentes y `css/pdf/record.css` las usa también el PDF)
  - Para producción: `Dockerfile` y `docker/entrypoint.sh`
- **Dependencias Python**: todas las de `requirements.txt` se importan al arrancar (settings, `INSTALLED_APPS` o middleware). La excepción es WeasyPrint, que se importa solo al exportar: sin ella, la app arranca y la exportación muestra un error (inferido por el import diferido en `export.py`).
- **Servicios**:
  - Una base de datos alcanzable.
  - Con `DEBUG=False`, credenciales de Cloudinary válidas (sin ellas el proceso no arranca).
  - SMTP es opcional.
- **Variables**: `SECRET_KEY` y `DATABASE_URL` siempre; las de Cloudinary en producción.

## 12. Problemas detectados

### 12.1 Usabilidad

| ID | Problema | Evidencia |
|---|---|---|
| U1 | **No hay vista de lectura de una nota.** "Abrir nota" en el expediente y en "Últimas notas" del dashboard lleva al formulario de edición; leer es editar (lo mitiga el aviso de cambios sin guardar) | `record/notes.html`, `dashboard.html` → `note_edit` |
| U2 | La pestaña Notas muestra **todas las notas completas, sin paginación ni búsqueda** por texto o fecha. Con un paciente de años de terapia se vuelve inmanejable (inferido) | `PatientDetailView`, `record/notes.html` |
| U3 | **La imagen de una nota solo se ve dentro del editor.** No se ve en la lista; en pacientes dados de baja y en notas archivadas no se puede ver en ningún lado (el editor excluye ambos casos); tampoco sale en el PDF | `NoteUpdateView.get_queryset`, `export.py` |
| U4 | **Agregar familiares requiere JavaScript**: los formsets tienen `extra=0` y el botón "Agregar" solo funciona con JS. Es la única captura que no tiene alternativa sin JS | `forms/family.py`, `patient-form.js` |
| U5 | El cuestionario médico es fijo (9 preguntas, sin "otro" ni observaciones). Lo que no encaja hay que escribirlo en una nota | `constants.py`, `MedicalHistory` |
| U6 | La búsqueda es solo por nombre y apellido (no por teléfono, correo ni fecha de nacimiento) | `PatientListView.get_queryset` |
| U7 | Sin agenda, citas ni recordatorios: el "qué paciente sigue" no existe en el sistema. Es alcance, no defecto | — |
| U8 | Exportar a PDF pide la contraseña **cada vez** (decisión de seguridad que suma fricción) | `PatientExportView` |
| U9 | Si se pierde el teléfono y los códigos de recuperación, no hay autoservicio: hay que borrar el dispositivo a mano en la base | `SECURITY_CHECKLIST.md` D2 |
| U10 | El consentimiento del dictado se guarda **por navegador**, no por usuario. En un equipo compartido lo acepta uno para todos | `note-editor.js` (`localStorage`) |
| U11 | Editar el expediente desde "Editar datos" abre siempre la sección "Datos personales"; para historial o familia hay que cambiar de pestaña o entrar desde la pestaña correspondiente. Funciona, pero son dos juegos de pestañas (lectura y edición) parecidos | `patient_detail.html`, `patient_form.html` |

### 12.2 Técnicos, seguridad y cumplimiento

| ID | Problema | Evidencia | Severidad |
|---|---|---|---|
| T1 | **La bitácora de accesos tiene huecos.** Solo registra la apertura del expediente (`PatientDetailView`) y la exportación. El editor de notas (que muestra la nota completa y su imagen), la edición del paciente y el enlace directo desde "Últimas notas" del dashboard **no dejan registro**. Además, no hay pantalla ni política de retención | `grep AccessLog.record` → 2 usos | Alta |
| T2 | **"Nada se pierde" no aplica a las imágenes.** Al reemplazar o quitar la foto del paciente o la imagen de una nota, el archivo anterior queda huérfano y `cleanup_orphan_media --delete` lo borra, aunque el historial de cambios diga "actualizada" o "eliminada". Si las imágenes de notas forman parte del expediente, esto choca con la conservación que invoca el propio código (inferido) | `patients/media.py` (docstring), `changes.py` | Alta |
| T3 | **El PDF no es el expediente completo**: excluye las notas archivadas y todas las imágenes. Si se usa para entregar o conservar el expediente, falta información (inferido) | `export.py` (`notes.active()`, docstring) | Media |
| T4 | Borrar un `Psychologist` borra en cascada todos sus pacientes y notas. Hoy no hay pantalla para hacerlo, pero un borrado por shell o por admin destruiría expedientes que la NOM-004 obliga a conservar (inferido) | `Patient.psychologist` `on_delete=CASCADE` | Media |
| T5 | **Credenciales antiguas en el historial de git** (MySQL y `SECRET_KEY` de 2025). No están en el código actual. Su rotación y si el repositorio es o fue público son (no determinable) | `SECURITY_CHECKLIST.md` A/B | Alta si no se rotaron |
| T6 | **Falta el aviso de privacidad y los términos** (LFPDPPP). La app trata datos sensibles de salud, con encargados en EE. UU. (Render en `oregon`, Cloudinary) y reconocimiento de voz de terceros. El propio código lo marca como pendiente | `base_landing.html` (comentario), `render.yaml` | Alta (legal) |
| T7 | **El registro es abierto** y crea la sesión de inmediato, sin verificar el correo ni la cédula. Cualquiera puede presentarse como psicólogo | `RegisterView.form_valid` | Media |
| T8 | La 2FA es **opcional** para una app con datos clínicos | `two_factor.py`, checklist D2 | Media |
| T9 | Los correos se envían en hilos daemon sin reintentos ni cola: un reinicio o un timeout del worker pierde el correo sin aviso al usuario (inferido) | `accounts/mail.py` | Baja |
| T10 | El historial médico son 9 columnas fijas: cambiar o agregar preguntas exige una migración y tocar `constants.py`, `changes.py` y el PDF | `models/medical.py` | Media (evolución) |
| T11 | Las migraciones iniciales se regeneraron el 2026-12-12. Una base con datos de la versión 2025 no se puede actualizar con `migrate` (inferido) | `0001_initial.py` "Generated … 2026-12-12" | Media si hay datos antiguos |
| T12 | No hay derechos ARCO de autoservicio ni baja de cuenta (el psicólogo no puede exportar o cerrar su cuenta). Tampoco hay respaldos definidos en el repositorio (no determinable si el proveedor de PostgreSQL los hace) | — | Media |
| T13 | La búsqueda de pacientes carga todos los nombres del psicólogo y filtra en Python. Está documentado como aceptable para cientos de pacientes, pero no escala a consultorios grandes | `PatientListView` | Baja |
| T14 | Un solo psicólogo por paciente: no hay clínicas, roles, supervisión ni pacientes compartidos. Es una limitación de modelo si el negocio crece | `permissions.py` | Según el negocio |
| T15 | Deuda menor: `CLAUDE.md` vacío; `accounts/views/__init__.py` exporta solo parte de las vistas; `delete_word_clouds` sobra tras ejecutarse; `constants.py` tiene comentarios en inglés y estructura de diccionarios en lugar de modelo | Varios | Baja |
| T16 | Las 220 pruebas y el CI **no se ejecutaron** en este análisis: que pasen es (no determinable) | `*/tests/` | — |

Lo que **ya está bien resuelto** y conviene no perder:
- Aislamiento centralizado entre psicólogos con prueba que obliga a usarlo.
- CSP estricta, HSTS, cookies seguras, Permissions-Policy, `noindex` por defecto.
- Límite de intentos coherente entre contraseña, 2FA, desactivación y exportación.
- Imágenes privadas y sin metadatos; historial sin hashes de contraseña; logs sin tokens ni datos clínicos.
- Bitácora append-only con triggers; archivado en vez de borrado.
- Accesibilidad: foco, resumen de errores, `aria-*` y funcionamiento sin JS en casi todo.

## 13. Recomendaciones para la versión mejorada

### Conservar (lógica de negocio valiosa)

| Prioridad | Qué |
|---|---|
| Alta | El **modelo de aislamiento** (`PsychologistScopedMixin` + `OWNER_PATHS` + prueba de cobertura) y la regla "lo ajeno responde 404" |
| Alta | **Archivar en vez de borrar** (pacientes y notas), el historial de cambios legible y la bitácora append-only |
| Alta | La pila de seguridad de cuenta: axes, 2FA con códigos de recuperación, recuperación con límites y cierre por inactividad |
| Alta | El **alta progresiva** (4 datos obligatorios) y la edición por secciones con formsets |
| Media | El editor de notas: borrador local, aviso de cambios sin guardar, dictado con consentimiento |
| Media | El almacenamiento privado de imágenes con URL firmada y la limpieza de EXIF |
| Media | El sistema de diseño (`design/DESIGN.md`) con sus reglas de privacidad en la interfaz |
| Media | La infraestructura: Docker, Render, CI con pruebas, ruff, pip-audit y gitleaks |

### Rediseñar

| Prioridad | Qué |
|---|---|
| Alta | **Bitácora completa**: registrar toda lectura de datos clínicos (editor de nota, edición, imagen, PDF) y dar una pantalla "¿Quién vio este expediente?" con política de retención |
| Alta | **Conservación de imágenes**: no borrar las versiones anteriores de imágenes de notas (o versionarlas) si forman parte del expediente; alinear `cleanup_orphan_media` con el historial |
| Alta | **Vista de lectura de la nota** separada del editor, con su imagen visible también en pacientes y notas archivados |
| Alta | Aviso de privacidad, términos y consentimiento informado; decidir la región de datos o los contratos (DPA) con Render, Cloudinary y el proveedor de PostgreSQL |
| Media | Notas: paginación, búsqueda por texto y rango de fechas, y filtros |
| Media | PDF: opción de incluir notas archivadas e imágenes para un expediente íntegro |
| Media | Historial médico como catálogo configurable (pregunta + respuesta + observaciones) en lugar de 9 columnas |
| Media | Registro con verificación de correo y, si el negocio lo pide, validación de cédula. Valorar la 2FA obligatoria |
| Media | Correo con un proveedor transaccional y cola o reintentos (en lugar de Gmail y hilos daemon) |
| Media | Proteger los expedientes frente al borrado de la cuenta (`PROTECT` o baja lógica del psicólogo) |
| Baja | Búsqueda en la base (índices, `unaccent` en PostgreSQL) si crece la cartera; buscar también por teléfono y correo |
| Baja | Agregar familiares sin JS (una fila vacía en el servidor) |
| Baja | Consentimiento del dictado por usuario en lugar de por navegador |

### Eliminar

| Prioridad | Qué |
|---|---|
| Media | Las credenciales antiguas del historial de git (purgar con `git filter-repo`), tras rotarlas |
| Baja | El comando `delete_word_clouds` una vez ejecutado en producción |
| Baja | `CLAUDE.md` vacío (o llenarlo) y las exportaciones incompletas de `accounts/views/__init__.py` |

## 14. Preguntas abiertas

1. **Alcance de la "versión mejorada"**: el código ya pasó por un rediseño profundo. ¿Se construirá sobre este repositorio o desde cero? ¿Se mantiene Django y las plantillas en servidor?
2. **Datos en producción**: ¿hay psicólogos, pacientes o notas reales en la PostgreSQL de Render? ¿Hay datos de la base MySQL de 2025 que haya que migrar (las migraciones iniciales se regeneraron)?
3. **Credenciales**: ¿ya se rotaron la contraseña de MySQL, la `SECRET_KEY` antigua y las credenciales de PostgreSQL y Cloudinary que menciona el checklist? ¿El repositorio es o fue público?
4. **Normativa**: ¿hay que cumplir formalmente la NOM-004-SSA3-2012 y la LFPDPPP? En particular: ¿las imágenes de notas y las notas archivadas forman parte del expediente que debe conservarse y exportarse? ¿Por cuántos años?
5. **Bitácora de accesos**: ¿quién debe poder consultarla (el propio psicólogo, un administrador, un auditor)? ¿Qué retención?
6. **Usuarios y roles**: ¿siempre un psicólogo independiente por cuenta, o habrá clínicas con varios profesionales, recepción, supervisores o pacientes compartidos?
7. **Población**: el cuestionario (convulsiones febriles, escolaridad, padres o tutores) sugiere atención infantil. ¿Es el foco? ¿Hace falta registrar al tutor legal y su consentimiento?
8. **Contenido clínico**: ¿faltan secciones como motivo de consulta, diagnóstico (CIE-11 o DSM-5), plan de tratamiento, consentimiento informado o alta terapéutica? ¿Las 9 preguntas médicas vienen de un formato oficial o se pueden cambiar?
9. **Agenda y citas**: ¿la nueva versión debe incluir calendario, recordatorios al paciente o cobros?
10. **Registro**: ¿debe validarse la cédula profesional (por ejemplo, contra el Registro Nacional de Profesionistas) o aprobarse las cuentas a mano? ¿La 2FA debe ser obligatoria?
11. **Dictado**: ¿es aceptable seguir usando el reconocimiento de voz de Google o Microsoft, o se necesita una alternativa local o con contrato de privacidad?
12. **Infraestructura**: ¿la región en EE. UU. (Render `oregon`, Cloudinary) es aceptable, o los datos deben quedarse en México? ¿Quién respalda la base y con qué frecuencia?
13. **Correo**: ¿hay dominio y proveedor transaccional previstos para reemplazar Gmail?
14. **Uso real**: ¿hay usuarios hoy? ¿Qué partes les resultan poco intuitivas? Esto orientaría el rediseño mejor que la lectura del código.
