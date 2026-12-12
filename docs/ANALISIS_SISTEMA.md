# Análisis del sistema existente — SigmundFiles

> Fecha: 2026-12-12 · Rama `main`, commit `d8cfb1a` ("Guardado de fotos").
> Alcance: análisis **solo lectura**. No se ejecutó el sistema, ni las pruebas, ni migraciones, ni instalaciones.
> Este documento sustituye la versión anterior (basada en `3013504`). Desde entonces cambiaron 4 archivos de código: `requirements.txt`, `sigmundfiles/settings.py`, `sigmundfiles/media_storage.py` (nuevo) y `sigmundfiles/tests.py` (nuevo): **las imágenes subidas ahora se guardan en Cloudinary como recursos privados**. El resto del código se verificó sin cambios con `git diff`.
>
> Convención: lo que no lleva marca se verificó leyendo el código. **(inferido)** = deducción no comprobada ejecutando. **(no determinable)** = no se puede saber con los archivos disponibles.

---

## 1. Resumen ejecutivo

- **SigmundFiles** es una aplicación web Django para **psicólogos en consulta privada** en México (`es-mx`, `America/Mexico_City`, "cédula profesional").
- Cada psicólogo es un usuario con correo y cédula y **solo ve a sus propios pacientes**: la regla está centralizada en `patients/permissions.py` y cubierta por pruebas.
- Por paciente lleva un **expediente**: datos personales y foto, **historial médico fijo de 9 preguntas** (Nunca / Pasado / Presente), familia (padres o tutores, hermanos, personas del hogar) y **notas de sesión**.
- Las notas se escriben o se **dictan por voz** (Web Speech API), guardan borrador local, admiten una imagen y **no se borran: se archivan y restauran**.
- Fotos, imágenes de notas y nubes de palabras se guardan en **Cloudinary como privadas**, con URLs firmadas que caducan (1 h). Sin credenciales, se usa el disco local.
- Todo cambio clínico queda **auditado** con `django-simple-history`, sin pantalla para consultarlo.
- Cada nota recalcula una **nube de palabras** por paciente que **ninguna pantalla muestra**. Hay código de **OCR sin conectar**.
- Propósito de negocio (inferido): sustituir el expediente en papel y reducir el tiempo de captura entre sesiones.
- Estado: rediseño reciente y cuidado (accesibilidad, privacidad, pruebas). Huecos: no se puede dar de baja a un paciente, no hay recuperación de contraseña ni exportación, y **la imagen Docker no se puede construir con la configuración actual** (ver T1).

## 2. Stack tecnológico

| Capa | Tecnología | Versión (fuente) | Notas |
|---|---|---|---|
| Lenguaje | Python | 3.12 (`Dockerfile`: `python:3.12-slim`) | No hay `.python-version` |
| Framework web | Django | 5.0.1 (`requirements.txt`) | Rama 5.0 sin soporte de seguridad desde abril de 2025 (inferido por el calendario de Django) |
| Auditoría | django-simple-history | 3.4.0 | En Psychologist, Patient, Parent, Sibling, HouseholdMember, MedicalHistory, Note |
| Imágenes | Pillow | 11.2.1 | `ImageField` |
| Almacenamiento de archivos | cloudinary (SDK) | 1.48.0 | `sigmundfiles/media_storage.py` (storage propio, no `django-cloudinary-storage`) |
| Configuración | python-dotenv 1.0.0, dj-database-url 2.3.0 | requirements | `.env` cargado en `settings.py` |
| Base de datos | PostgreSQL vía `psycopg[binary]` | 3.3.10 | Cualquier motor por `DATABASE_URL`; acepta `sqlite:///` |
| Estáticos | WhiteNoise | 6.8.2 | `CompressedManifestStaticFilesStorage` tolerante (`sigmundfiles/storage.py`) |
| Servidor | Gunicorn | 23.0.0 | |
| NLP / nube | nltk 3.8.1, wordcloud 1.9.4, matplotlib 3.8.2, numpy 1.26.4 | requirements | Datos `punkt` y `stopwords` descargados en la imagen Docker |
| OCR (sin uso) | transformers, torch, opencv, pytesseract | **no** están en requirements | El código de `patients/services/ocr*` fallaría al importarse |
| Frontend | Plantillas Django + CSS propio con tokens + JS vanilla | `static/` | Sin build ni framework JS. Fuentes Inter y Newsreader autoalojadas |
| Navegador | Web Speech API (`es-MX`) | `static/js/patients/note-editor.js` | El audio lo procesa Google (Chrome) o Microsoft (Edge) |
| Contenedor / hosting | Docker + Render (Blueprint) | `Dockerfile`, `render.yaml` | Plan `starter` con disco persistente (ahora innecesario, ver T4) |

## 3. Mapa de archivos

Leyenda: ✅ Esencial · ⚙️ Configuración / soporte · ❓ Posiblemente sin uso / muerto / duplicado

```
proyecto-psicologos/
├── manage.py                         ✅ CLI de Django
├── requirements.txt                  ✅ Dependencias fijadas
├── .env                              ⚙️ NO versionado. Contiene SECRET_KEY, DATABASE_URL (PostgreSQL con usuario y contraseña)
│                                        y CLOUDINARY_* (API key y API secret). Ver T7
├── .env.example                      ⚙️ Plantilla de variables. NO incluye las variables CLOUDINARY_* (T3)
├── .gitignore / .dockerignore        ⚙️ Excluyen .env, db.sqlite3, media, staticfiles, docs, design
├── .gitattributes                    ⚙️
├── Dockerfile                        ⚙️ Imagen de producción. Su paso collectstatic falla con el settings actual (T1)
├── docker/entrypoint.sh              ⚙️ Aplica migraciones (RUN_MIGRATIONS) y lanza Gunicorn
├── render.yaml                       ⚙️ Blueprint de Render. Sin variables CLOUDINARY_*; disco y MEDIA_ROOT ya innecesarios (T4)
├── db.sqlite3                        ❓ Local, no versionado; solo se usa si DATABASE_URL=sqlite
├── CLAUDE.md                         ❓ Vacío (0 bytes)
│
├── sigmundfiles/                     ✅ Proyecto Django
│   ├── settings.py                   ✅ Config por entorno. Exige SECRET_KEY y DATABASE_URL; exige Cloudinary si DEBUG=False
│   ├── urls.py                       ✅ '', admin/, accounts/, patients/ + /media/ (solo con DEBUG)
│   ├── media_storage.py              ✅ PrivateCloudinaryStorage: subida privada, nombre aleatorio, URL firmada con caducidad
│   ├── storage.py                    ⚙️ Storage de estáticos que no tumba la página si falta un archivo
│   ├── tests.py                      ⚙️ 3 pruebas del storage de Cloudinary (API simulada)
│   ├── wsgi.py                       ✅ Entrada WSGI (Gunicorn)
│   └── asgi.py                       ❓ Generado por Django, no se usa
│
├── accounts/                         ✅ Psicólogos: registro, login, perfil, dashboard
│   ├── models.py                     ✅ Psychologist (AbstractUser, login por email)
│   ├── urls.py                       ✅ login, logout, register, profile, profile/edit, profile/password, dashboard
│   ├── views/auth.py                 ✅ LoginView, LogoutView (solo POST), RegisterView, ErrorSummaryMixin
│   ├── views/profile.py              ✅ DashboardView, ProfileView, ProfileEditView, PasswordChangeView
│   ├── views/landing.py              ✅ LandingView (portada pública)
│   ├── views/__init__.py             ⚙️ Reexporta vistas (omite PasswordChangeView; sin efecto)
│   ├── forms/auth.py                 ✅ LoginForm, PsychologistRegistrationForm
│   ├── forms/profile.py              ✅ ProfileEditForm, PasswordForm
│   ├── context_processors.py         ✅ nav_section (menú activo)
│   ├── migrations/0001_initial.py    ✅ Psychologist + HistoricalPsychologist
│   ├── admin.py                      ❓ Vacío: ningún modelo registrado en /admin/
│   └── tests/test_auth.py            ⚙️ 4 pruebas de acceso
│
├── patients/                         ✅ Expediente clínico
│   ├── models/patient.py             ✅ Patient
│   ├── models/family.py              ✅ Parent, Sibling, HouseholdMember
│   ├── models/medical.py             ✅ MedicalHistory (9 campos N/P/A)
│   ├── models/notes.py               ✅ Note (archivable) y WordCloud
│   ├── models/__init__.py            ✅ Reexporta modelos (con imports sobrantes)
│   ├── constants.py                  ✅ MEDICAL_HISTORY_QUESTIONS (textos de las 9 preguntas)
│   ├── permissions.py                ✅ PsychologistScopedMixin, scope_to, OWNER_PATHS
│   ├── urls.py                       ✅ Rutas de pacientes y notas
│   ├── views/patient.py              ✅ Lista+búsqueda, alta, expediente con pestañas, edición por secciones
│   ├── views/notes.py                ✅ Crear, editar, archivar, restaurar nota
│   ├── forms/base.py                 ✅ AccessibleFormMixin, error_entries, DateInput
│   ├── forms/patient.py              ✅ PatientForm (foto ≤5 MB)
│   ├── forms/medical.py              ✅ MedicalHistoryForm (guardado parcial)
│   ├── forms/family.py               ✅ Formsets de familiares (FAMILY_GROUPS)
│   ├── forms/notes.py                ✅ NoteForm (imagen ≤8 MB, duración 1–600)
│   ├── services/word_cloud_service.py ✅ Importado por views/notes.py; su resultado no se muestra (U5)
│   ├── services/text_analysis_service.py ✅ Tokeniza y genera el PNG de la nube
│   ├── services/ocr_service.py       ❓ OCR con TrOCR. Sin uso; dependencias no instaladas
│   ├── services/ocr/trocr_service.py ❓ OCR con Tesseract + OpenCV (el nombre dice TrOCR). Sin uso
│   ├── services/ocr/error_handler.py ❓ Mensajes de error de OCR. Sin uso
│   ├── templatetags/patient_extras.py ⚙️ Filtros get_choice_display, years_since
│   ├── migrations/0001…0004          ✅ Esquema (reiniciado el 2026-12-12, ver T8)
│   ├── admin.py                      ❓ Vacío
│   └── tests/                        ⚙️ factories, test_flows (~15 pruebas), test_isolation (~20 pruebas)
│
├── templates/                        ✅ Todas las pantallas (ver §8)
│   ├── base_landing / base_auth / base_dashboard / base_error.html   ✅ Layouts
│   ├── landing.html                  ✅ Portada pública
│   ├── 400/403/403_csrf/404/500.html ✅ Páginas de error (Django las usa por nombre)
│   ├── accounts/*.html               ✅ login, register, dashboard, profile, profile_edit, password_change
│   ├── patients/*.html, form/, record/, notes/  ✅ Lista, alta/edición, expediente, notas
│   └── includes/*.html               ✅ brand, field, error_summary, messages, icon (SVG inline), head_brand
│
├── static/
│   ├── css/, js/, fonts/             ✅ Todos los archivos están referenciados
│   ├── img/brand/                    ✅ Logo, favicons, iconos del manifest
│   │   ├── favicon-32.png            ❓ Sin referencias
│   │   └── logo-mono.svg             ❓ Sin referencias (documentado para impresión)
│   ├── img/empty/patients.svg        ✅ Ilustración de estado vacío
│   ├── img/DESIGN.md                 ❓ Copia (con diferencias) de design/DESIGN.md; en desarrollo se publicaría en /static/
│   └── site.webmanifest              ⚙️ PWA mínima (sin service worker)
│
├── design/DESIGN.md                  ⚙️ Sistema de diseño (marca, tokens, componentes, reglas de privacidad)
└── docs/ANALISIS_SISTEMA.md          ⚙️ Este documento
```

## 4. Arquitectura

Monolito Django renderizado en servidor (MPA), sin API ni frontend separado. JavaScript solo como mejora progresiva: todo funciona sin JS salvo agregar familiares y el dictado.

Capas:

1. **Presentación**: plantillas Django + CSS por componentes + JS vanilla por pantalla.
2. **Vistas** (class-based views): `accounts.views.*`, `patients.views.*`. Toda vista clínica hereda `PsychologistScopedMixin`: exige sesión y filtra por dueño; lo ajeno responde 404.
3. **Formularios**: validación y reglas de entrada (`forms/`), con `AccessibleFormMixin`.
4. **Servicios**: nube de palabras (síncrona, dentro de la petición). OCR sin conectar.
5. **Modelos / ORM**: `accounts.Psychologist`, `patients.*` y tablas `Historical*`.
6. **Almacenamiento de archivos**: `STORAGES['default']` = `PrivateCloudinaryStorage` si hay credenciales y no son pruebas; si no, `FileSystemStorage` en `MEDIA_ROOT`.
7. **Infraestructura**: PostgreSQL, Cloudinary, WhiteNoise para estáticos, Gunicorn en Docker sobre Render.

```mermaid
flowchart LR
    subgraph Navegador
        UI[Plantillas HTML + CSS]
        JS[JS: app-shell, auth,<br/>patient-form, note-editor]
        SR[Web Speech API]
    end
    SR -. audio .-> VOZ[(Google / Microsoft<br/>reconocimiento de voz)]
    JS --> SR
    UI -- formularios HTML --> GUN[Gunicorn]
    UI -. "&lt;img&gt; con URL firmada (1 h)" .-> CLD[(Cloudinary<br/>recursos privados)]
    subgraph Contenedor Docker
        GUN --> WN[WhiteNoise<br/>/static/]
        GUN --> MW[Middleware: sesión, CSRF,<br/>auth, messages, history]
        MW --> URL[sigmundfiles/urls.py]
        URL --> ACC[accounts.views<br/>landing, login, registro,<br/>dashboard, perfil]
        URL --> PAT[patients.views<br/>pacientes y notas]
        PAT --> PERM[permissions.py<br/>PsychologistScopedMixin]
        PAT --> FRM[forms]
        ACC --> FRM
        PAT --> WCS[WordCloudService<br/>NLTK + wordcloud + matplotlib]
        PERM --> ORM[Modelos Django<br/>+ simple-history]
        FRM --> ORM
        WCS --> ORM
        ORM --> STO[media_storage.py<br/>PrivateCloudinaryStorage]
        OCR[[services/ocr*<br/>sin conectar]]:::dead
    end
    ORM --> DB[(PostgreSQL)]
    STO -- subida firmada con API secret --> CLD
    STO -. sin credenciales .-> MEDIA[(MEDIA_ROOT local)]
    classDef dead stroke-dasharray: 5 5,opacity:0.6
```

Cómo funciona el almacenamiento privado (`sigmundfiles/media_storage.py`):
- Al guardar, el nombre original se descarta: se guarda como `<CLOUDINARY_FOLDER>/<carpeta>/<uuid>.<ext>` (p. ej. `sigmundfiles/patient_photos/3f…a.jpg`) con `type='private'`.
- La base de datos guarda ese nombre; `url()` genera en cada render una URL de descarga firmada que caduca a los `CLOUDINARY_URL_TTL` segundos (3600 por defecto).
- Solo las vistas que ya pasaron el filtro por psicólogo pintan esas URLs; una URL filtrada deja de servir al caducar.
- `delete()` destruye el recurso en Cloudinary; `exists()` siempre devuelve `False` (los nombres no chocan); `_open()` descarga por HTTP.

## 5. Funcionalidades

| # | Funcionalidad | Archivos | Entradas | Salidas | Reglas de negocio |
|---|---|---|---|---|---|
| F1 | Portada pública | `accounts/views/landing.py`, `templates/landing.html` | — | HTML | Solo promete lo que existe (comentario en plantilla). Con sesión, el CTA va al dashboard |
| F2 | Registro de psicólogo | `RegisterView`, `PsychologistRegistrationForm` | Nombre(s), apellidos, correo, cédula, institución (opc.), contraseña ×2 | Cuenta creada, sesión iniciada, dashboard | Correo en minúsculas y único sin distinguir mayúsculas. Cédula única (iexact). `username` = correo. Validadores de contraseña de Django. Con sesión, redirige |
| F3 | Inicio de sesión | `LoginView`, `LoginForm` | Correo, contraseña | Sesión; dashboard o `next` | Correo sin distinguir mayúsculas; mensajes genéricos |
| F4 | Cerrar sesión | `LogoutView` | POST | Login con aviso | Solo POST |
| F5 | Dashboard | `DashboardView`, `accounts/dashboard.html` | — | Saludo por hora; nº de pacientes; notas de los últimos 7 días (por `created_at`); fecha de la última nota; 6 pacientes recientes; 5 últimas notas | Solo datos propios; excluye archivadas. Sin pacientes: estado vacío con CTA |
| F6 | Perfil | `ProfileView`, `ProfileEditView`, `PasswordChangeView` | Nombre, apellidos, correo, institución / contraseñas | Datos actualizados | Correo único; `username` sigue al correo. **La cédula no se puede editar**. El cambio de contraseña mantiene esta sesión y cierra las demás |
| F7 | Lista y búsqueda de pacientes | `PatientListView` | `q` (≤100), `page` | Tarjetas paginadas (24) por apellido, con foto | Todas las palabras deben estar en nombre+apellido, sin acentos ni mayúsculas (filtrado en Python). Distingue "sin pacientes" de "sin resultados" |
| F8 | Alta de paciente | `PatientCreateView`, `PatientForm`, `form/personal.html` | Foto (opc.), nombre, apellidos, nacimiento, género + opcionales (teléfono, correo, dirección; en "Más datos": lugar de nacimiento, escolaridad, estado civil, religión, acude por voluntad propia) | Paciente del usuario; redirige al expediente | Obligatorios: nombre, apellidos, nacimiento, género. Nacimiento no futuro y ≤120 años. Foto ≤5 MB; se sube a Cloudinary privada con nombre aleatorio |
| F9 | Expediente con pestañas | `PatientDetailView`, `patient_detail.html`, `record/*` | `?seccion=resumen|datos|historial|familia|notas`, `archivadas=1` | Resumen (última nota, antecedentes "Presente", % completo, datos clave), datos, historial, familia, notas | Completitud = 4 bloques: básicos (siempre) + contacto (teléfono y dirección) + historial + familia. Pestaña desconocida → resumen |
| F10 | Edición por secciones | `PatientUpdateView` | `?seccion=datos|historial|familia` + formulario | Cambios guardados; vuelve a la pestaña | Cada sección se guarda por separado. Historial: guardado parcial; no se crea registro sin respuestas. Familia: 3 formsets en `transaction.atomic` (un error no guarda nada). Quitar foto con casilla |
| F11 | Historial médico | `MedicalHistory`, `constants.py`, `forms/medical.py` | 9 respuestas N/P/A | Registro 1:1 | Preguntas fijas en código; vacío = sin capturar |
| F12 | Familia | `forms/family.py`, `form/family*.html`, `patient-form.js` | Padres/tutores, hermanos (+ adicciones), hogar (nombre, parentesco, antecedentes) | Registros por paciente | Altas y bajas una por una con "Deshacer". Fecha de nacimiento opcional y no futura. No se puede tocar un familiar de otro paciente (probado) |
| F13 | Crear nota | `NoteCreateView`, `NoteForm`, `notes/form.html`, `note-editor.js` | Fecha de sesión (hoy por defecto), duración (opc.), contenido, imagen (opc.) | Nota guardada, nube recalculada, pestaña Notas | Fecha no futura; duración 1–600; contenido no vacío; imagen ≤8 MB (a Cloudinary). Aviso sin datos clínicos |
| F14 | Editar nota | `NoteUpdateView` | Igual + quitar imagen | Nota actualizada; nº de revisiones | Solo notas activas. "Editada" si se modificó >60 s después de crearse |
| F15 | Archivar / restaurar nota | `NoteArchiveView`, `NoteRestoreView`, `notes/archive.html` | Confirmación (POST) | `archived_at` puesto/quitado; nube recalculada | Sin borrado físico. Archivar no cuenta como edición |
| F16 | Dictado por voz | `note-editor.js` + diálogo en `notes/form.html` | Voz | Texto al final de la nota | Consentimiento previo (se guarda solo "yes" en `localStorage`). Sin soporte: botón deshabilitado con explicación |
| F17 | Borrador local | `note-editor.js` | Escritura | Borrador en `sessionStorage` por paciente/nota; aviso al salir con cambios | Se borra al cerrar la pestaña o al enviar |
| F18 | Nube de palabras | `word_cloud_service.py`, `text_analysis_service.py`, `WordCloud` | Notas activas del paciente | PNG en Cloudinary (`word_clouds/`) + frecuencias JSON | Una por paciente; se rehace completa en cada cambio; si falla se registra y la nota se guarda igual. **No se muestra** |
| F19 | Almacenamiento privado de imágenes | `media_storage.py`, `settings.py` | Archivos de F8, F13, F18 | Recurso privado + URL firmada temporal | Nombre aleatorio; URL caduca (TTL); en pruebas nunca se usa Cloudinary; en producción es obligatorio; valida que la API key sea numérica |
| F20 | Auditoría | `simple_history` + `HistoryRequestMiddleware` | Automático | Tablas `Historical*` con usuario y fecha | Solo se muestra el conteo de revisiones de una nota |
| F21 | Admin de Django | `/admin/` | — | — | Activo pero sin modelos registrados |

## 6. Flujos principales

### 6.1 Registro e inicio de sesión

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant B as Navegador
    participant V as RegisterView / LoginView
    participant F as Forms
    participant DB as PostgreSQL
    P->>B: Abre / y pulsa "Crear cuenta"
    B->>V: GET /accounts/register/
    V-->>B: Formulario
    P->>B: Llena datos y envía
    B->>V: POST /accounts/register/
    V->>F: PsychologistRegistrationForm.is_valid()
    F->>DB: ¿correo o cédula ya existen? (iexact)
    alt errores
        V-->>B: Formulario + resumen de errores enlazado a cada campo
    else válido
        F->>DB: INSERT Psychologist (+ histórico)
        V->>V: login()
        V-->>B: 302 /accounts/ (dashboard) + "Cuenta creada"
    end
    Note over P,DB: Login: POST /accounts/login/ → correo normalizado → authenticate → 302 dashboard
```

### 6.2 Alta de paciente con foto y completado del expediente

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant B as Navegador
    participant C as PatientCreateView
    participant S as PrivateCloudinaryStorage
    participant CL as Cloudinary
    participant U as PatientUpdateView
    participant DB as PostgreSQL
    P->>B: "Nuevo paciente" → 4 datos + foto (vista previa local)
    B->>C: POST multipart /patients/create/
    C->>C: PatientForm válido; psychologist = request.user
    C->>S: save("patient_photos/<nombre original>")
    S->>CL: upload(type=private, public_id=sigmundfiles/patient_photos/<uuid>)
    CL-->>S: public_id + formato
    C->>DB: INSERT Patient (photo = nombre aleatorio) + histórico
    C-->>B: 302 /patients/<id>/
    B->>C: GET expediente
    C->>S: photo.url → URL firmada (caduca en 1 h)
    B->>CL: GET imagen con la URL firmada
    P->>B: "Editar datos" → Historial (respuestas parciales) → Familia (filas con JS)
    B->>U: POST /patients/<id>/edit/?seccion=historial | familia
    U->>DB: guarda la sección (familia en una transacción)
    U-->>B: 302 expediente en la pestaña editada
```

### 6.3 Nota de sesión (escribir o dictar)

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant B as Navegador (note-editor.js)
    participant VZ as Servicio de voz del navegador
    participant V as NoteCreateView
    participant W as WordCloudService
    participant DB as PostgreSQL
    participant CL as Cloudinary
    P->>B: Expediente → "Nueva nota"
    B->>V: GET /patients/<id>/notes/create/ (404 si no es suyo)
    B->>B: ¿Borrador en sessionStorage? → ofrecer recuperarlo
    opt Dictado
        P->>B: "Dictar" (la primera vez, diálogo de consentimiento)
        B->>VZ: audio
        VZ-->>B: texto final → se agrega a la nota
    end
    B->>B: autoguardado del borrador (800 ms)
    P->>B: "Guardar nota"
    B->>V: POST multipart
    V->>V: NoteForm válido
    V->>CL: imagen (si hay) como recurso privado
    V->>DB: INSERT Note (+ histórico)
    V->>W: refresh_word_cloud(paciente) (síncrono)
    W->>DB: lee todas las notas activas
    W->>CL: borra la nube anterior y sube el PNG nuevo
    W->>DB: UPSERT WordCloud
    V-->>B: 302 expediente ?seccion=notas + "Nota guardada."
```

### 6.4 Archivar y restaurar una nota

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant B as Navegador
    participant A as NoteArchiveView
    participant R as NoteRestoreView
    participant DB as PostgreSQL
    P->>B: Abrir nota → "Archivar nota"
    B->>A: GET /patients/notes/<id>/archive/ (página de confirmación)
    P->>B: Confirmar
    B->>A: POST
    A->>DB: UPDATE archived_at = now (solo ese campo)
    A->>A: refresh_word_cloud
    A-->>B: 302 pestaña Notas
    P->>B: "Ver notas archivadas" → "Restaurar nota"
    B->>R: POST /patients/notes/<id>/restore/
    R->>DB: UPDATE archived_at = NULL
    R-->>B: 302 pestaña Notas
```

### 6.5 Búsqueda y consulta antes de la sesión

Dashboard (pacientes recientes, últimas notas) o Pacientes → búsqueda `?q=` sin acentos → tarjeta → Expediente (Resumen: última nota y antecedentes presentes) → pestaña Notas. Todas las consultas pasan por `scope_to(user, …)`.

## 7. Modelo de datos

Fuente: `accounts/models.py`, `patients/models/*.py`, migraciones `0001–0004`.

```mermaid
erDiagram
    PSYCHOLOGIST ||--o{ PATIENT : "atiende (CASCADE)"
    PATIENT ||--o| MEDICAL_HISTORY : "tiene (1:1)"
    PATIENT ||--o{ PARENT : "padres/tutores"
    PATIENT ||--o{ SIBLING : "hermanos"
    PATIENT ||--o{ HOUSEHOLD_MEMBER : "viven en el hogar"
    PATIENT ||--o{ NOTE : "notas de sesión"
    PATIENT ||--o{ WORD_CLOUD : "nube (máx. 1 'individual')"

    PSYCHOLOGIST {
        bigint id PK
        string email UK "login (USERNAME_FIELD)"
        string username UK "= email"
        string password "hash"
        string first_name
        string last_name
        string professional_license UK "cédula, 50"
        string institution "opcional"
        bool is_active
        bool is_staff
        datetime date_joined
        datetime last_login
        datetime updated_at
    }
    PATIENT {
        bigint id PK
        bigint psychologist_id FK
        image photo "nombre en Cloudinary"
        string first_name "obligatorio"
        string last_name "obligatorio"
        date birth_date "obligatorio"
        char gender "M/F/O obligatorio"
        string birthplace
        string education_level
        char marital_status "S/C/D/V o vacío"
        string email
        string phone "20"
        text address
        string religion
        bool voluntary_assistance "default true"
        datetime created_at
        datetime updated_at
    }
    MEDICAL_HISTORY {
        bigint id PK
        bigint patient_id FK,UK
        char asthma_allergies "N/P/A o vacío"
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
        text pathological_history
        bool has_addictions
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
        date session_date "default hoy"
        smallint duration_minutes "1-600 opcional"
        text content
        image image "nombre en Cloudinary"
        datetime created_at
        datetime updated_at
        datetime archived_at "NULL = activa"
    }
    WORD_CLOUD {
        bigint id PK
        bigint patient_id FK "nullable"
        string cloud_type "solo 'individual'"
        image image "nombre en Cloudinary"
        json data "frecuencias"
        datetime created_at
        datetime updated_at
    }
```

Cada modelo con `history = HistoricalRecords()` (todos salvo WordCloud) tiene su tabla `Historical<Modelo>` con copia completa de la fila por cambio, `history_date`, `history_type` (+/~/-) y `history_user`. `HistoricalPsychologist` **copia también el hash de contraseña** en cada cambio.

Flujo de datos:
- **Entrada**: solo formularios web. No hay importación CSV/Excel ni API.
- **Persistencia**: datos en PostgreSQL; archivos en Cloudinary (carpetas `<folder>/patient_photos/`, `notes_images/`, `word_clouds/`) o, sin credenciales, en `MEDIA_ROOT`.
- **Salida**: solo HTML. No hay exportación, impresión dedicada, PDF ni reportes.
- **Externo**: el audio del dictado va del navegador al proveedor de voz; el servidor nunca lo recibe. Las imágenes van del servidor a Cloudinary y del navegador las descarga directamente de Cloudinary.
- **Borrado**: borrar un psicólogo o paciente borra en cascada los datos clínicos (solo por shell o BD; no hay UI). Borrar filas en cascada **no** borra los archivos en Cloudinary (Django no llama `delete()` del archivo en cascada) (inferido): quedarían imágenes huérfanas.

## 8. Interfaz de usuario

| Pantalla | URL | Plantilla | Qué se puede hacer |
|---|---|---|---|
| Portada | `/` | `landing.html` | Leer funciones y seguridad; Crear cuenta / Ir a mi consultorio |
| Iniciar sesión | `/accounts/login/` | `accounts/login.html` | Entrar con correo; mostrar contraseña; ir a registro. **Sin "olvidé mi contraseña"** |
| Registro | `/accounts/register/` | `accounts/register.html` | Crear cuenta |
| Inicio | `/accounts/` | `accounts/dashboard.html` | Resumen, pacientes recientes, últimas notas; Nuevo paciente |
| Pacientes | `/patients/` | `patients/patient_list.html` | Buscar, paginar, abrir expediente, Nuevo paciente |
| Nuevo paciente | `/patients/create/` | `patient_form.html` + `form/personal.html` | Alta mínima; "Más datos" plegable |
| Expediente | `/patients/<id>/?seccion=…` | `patient_detail.html` + `record/*` | 5 pestañas; Editar datos; Nueva nota; notas archivadas; restaurar |
| Editar expediente | `/patients/<id>/edit/?seccion=datos|historial|familia` | `patient_form.html` + `form/*` | Editar cada sección por separado |
| Nota (nueva / editar) | `/patients/<id>/notes/create/`, `/patients/notes/<id>/edit/` | `notes/form.html` | Escribir, dictar, adjuntar imagen, borrador, archivar |
| Confirmar archivo | `/patients/notes/<id>/archive/` | `notes/archive.html` | Confirmar o cancelar (foco en Cancelar) |
| `/patients/<id>/notes/` | — | — | Solo redirige a la pestaña Notas |
| Perfil | `/accounts/profile/` | `accounts/profile.html` | Datos, conteos, último acceso; editar; cambiar contraseña |
| Editar perfil / contraseña | `/accounts/profile/edit/`, `/accounts/profile/password/` | `profile_edit.html`, `password_change.html` | Actualizar |
| Errores | — | `400/403/403_csrf/404/500.html` | Mensaje claro y enlaces de vuelta (500 sin depender de BD ni sesión) |

Navegación: sidebar fijo (drawer en móvil) con **Inicio · Pacientes · Perfil · Cerrar sesión**; migas de pan en pacientes y notas; pestañas por URL (`?seccion=`), por lo que el botón Atrás funciona. Accesibilidad: skip-link, `aria-current`, resumen de errores enfocado, `aria-describedby`, `prefers-reduced-motion`. Los títulos de pestaña no incluyen nombres de pacientes (regla del DESIGN.md).

## 9. Integraciones externas

| Integración | Dónde | Estado |
|---|---|---|
| **Cloudinary** (almacenamiento de imágenes, recursos privados + URLs firmadas) | `media_storage.py`, `settings.py` | Activa si hay credenciales; **obligatoria con `DEBUG=False`**. El `.env` local tiene credenciales, así que en desarrollo también sube a Cloudinary (inferido) |
| Reconocimiento de voz del navegador (Google en Chrome, Microsoft en Edge) | `note-editor.js` | Activa, con consentimiento explícito |
| PostgreSQL gestionado | `DATABASE_URL` | Activa. Proveedor concreto: no determinable (`.env` apunta a un servidor `postgres://`) |
| Render.com | `render.yaml` | Configurado; si está desplegado hoy: no determinable |
| Datos NLTK (`punkt`, `stopwords`) | `Dockerfile` | Descargados en build; en local hay que descargarlos a mano |
| Hugging Face (`microsoft/trocr-base-handwritten`), Tesseract | `services/ocr*` | Sin uso |
| Correo electrónico | — | **No existe** (sin `EMAIL_*`, sin recuperación de contraseña ni avisos) |
| Impresoras / hardware | — | No existe (solo el micrófono a través del navegador) |

## 10. Configuración y despliegue

**Variables de entorno** (`settings.py`, `.env.example`, `Dockerfile`):

| Variable | Obligatoria | Uso |
|---|---|---|
| `SECRET_KEY` | Sí (falla al arrancar sin ella) | Firma de sesiones y CSRF |
| `DATABASE_URL` | Sí (falla al arrancar sin ella) | `postgres://…` o `sqlite:///db.sqlite3` |
| `DEBUG` | No (False) | Con True: hosts locales y `/media/` servido por Django |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | **Sí con `DEBUG=False`** (falla al arrancar); opcionales en desarrollo | Almacenamiento privado. La API key debe ser numérica (se valida) |
| `CLOUDINARY_FOLDER` | No (`sigmundfiles`) | Carpeta raíz en Cloudinary |
| `CLOUDINARY_URL_TTL` | No (3600) | Segundos de validez de cada URL firmada |
| `CLOUDINARY_UPLOAD_PRESET` | No se usa | Está en el `.env` local pero el código lo anula a propósito |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | En producción | Listas separadas por comas |
| `RENDER_EXTERNAL_HOSTNAME` | Automática en Render | Se agrega a hosts y orígenes CSRF |
| `MEDIA_ROOT` | No | Solo para el almacenamiento local (sin Cloudinary) |
| `SECURE_HSTS_SECONDS` | No (0) | HSTS |
| `LOG_LEVEL` | No (INFO) | Logging a consola |
| `PORT`, `WEB_CONCURRENCY`, `GUNICORN_TIMEOUT`, `RUN_MIGRATIONS` | No | Contenedor |
| `NLTK_DATA`, `MPLCONFIGDIR` | Fijadas en el Dockerfile | Datos NLTK y caché de matplotlib |

**Puerto**: 8000 (contenedor y `runserver`).

**Instalación desde cero en local** (inferido de los archivos; no se ejecutó):
1. Python 3.12; `python -m venv .venv`; `pip install -r requirements.txt`.
2. `python -m nltk.downloader punkt stopwords`.
3. Copiar `.env.example` a `.env`; poner `SECRET_KEY`, `DATABASE_URL` (p. ej. `sqlite:///db.sqlite3`) y `DEBUG=True`. Agregar a mano las `CLOUDINARY_*` si se quiere probar con Cloudinary (no vienen en la plantilla).
4. `python manage.py migrate` y `python manage.py runserver`.
5. Pruebas: `python manage.py test`. Usan media temporal, simulan la nube y nunca usan Cloudinary. **Ojo**: crean la base de pruebas en el servidor de `DATABASE_URL`; con el `.env` actual sería el PostgreSQL remoto (inferido del comportamiento estándar de Django).

**Producción**: `Dockerfile` (collectstatic en build, migraciones en `entrypoint.sh`, Gunicorn, usuario sin privilegios) + `render.yaml` (plan starter, disco de 1 GB, `DEBUG=False`, `SECRET_KEY` generada). Con `DEBUG=False`: cookies seguras, `SECURE_PROXY_SSL_HEADER`, nosniff, referrer same-origin; **sin** `SECURE_SSL_REDIRECT`. No hay CI.

## 11. Requisitos mínimos para funcionar

- **Archivos**: `manage.py`; `sigmundfiles/` (settings, urls, wsgi, storage, media_storage); `accounts/` y `patients/` (modelos, vistas, formularios, urls, permissions, constants, migraciones, templatetags, servicios de nube y análisis de texto); `templates/`; `static/`; `requirements.txt`.
- **Dependencias**: Django, django-simple-history, Pillow, python-dotenv, dj-database-url, psycopg, whitenoise; cloudinary (si `USE_CLOUDINARY`); nltk, wordcloud, matplotlib y numpy (se importan al cargar `patients/views/notes.py`: sin ellos **no arranca ninguna URL**).
- **Datos NLTK** `punkt` y `stopwords`: sin ellos el sistema arranca, pero la nube falla y solo queda en el log (inferido de `refresh_word_cloud`).
- **Servicios**: base de datos accesible por `DATABASE_URL`; en producción, una cuenta de **Cloudinary**; en desarrollo sin Cloudinary, una carpeta escribible para `MEDIA_ROOT`.
- **Variables**: `SECRET_KEY`, `DATABASE_URL`; con `DEBUG=False` además `ALLOWED_HOSTS` (o Render) y las 3 `CLOUDINARY_*`.

## 12. Problemas detectados

### 12.1 Usabilidad

| ID | Problema | Evidencia |
|---|---|---|
| U1 | **No se puede dar de baja, archivar ni borrar un paciente**, ni corregir un alta duplicada. | No hay vista ni URL para ello |
| U2 | **No hay recuperación de contraseña**; quien la olvida queda fuera. | `login.html`; sin `EMAIL_*` |
| U3 | No se puede **exportar ni imprimir** el expediente ni las notas (habitual en un expediente clínico) (inferido). | Sin vistas de exportación |
| U4 | El **historial de cambios** existe pero no se puede consultar; solo se ve "N revisiones" de una nota. | `NoteUpdateView` |
| U5 | La **nube de palabras** se calcula, se sube a Cloudinary y no se muestra en ninguna pantalla. | Sin referencias en `templates/` |
| U6 | En el historial médico, una respuesta marcada **no puede volver a "sin respuesta"** (radios sin opción vacía) (inferido). | `forms/medical.py` |
| U7 | Las **preguntas médicas son fijas** y orientadas a niños (convulsiones febriles, catarros); no se pueden personalizar. | `constants.py` |
| U8 | La **cédula no se puede editar**; un error al registrarse no tiene arreglo desde la app. | `ProfileEditForm`, `profile.html` |
| U9 | Faltan agenda/citas, motivo de consulta, diagnóstico y plan de tratamiento (inferido como hueco funcional). | Modelos |
| U10 | La pestaña Notas muestra el **contenido completo** de cada nota sin truncar (inferido: puede quedar muy larga). | `record/notes.html` |
| U11 | El dictado solo agrega al final, no donde está el cursor; solo en navegadores con Web Speech API. | `note-editor.js` |
| U12 | Notas solo en texto plano, sin plantillas ni campos estructurados (inferido). | `Note.content` |
| U13 | Agregar familiares requiere JavaScript (`extra=0`). | `forms/family.py` |
| U14 | Guardar una nota espera la regeneración y subida de la nube a Cloudinary; puede sentirse lento (inferido). | `views/notes.py` |

### 12.2 Técnicos y de seguridad

| ID | Severidad | Problema | Evidencia |
|---|---|---|---|
| T1 | **Alta** | **La imagen Docker no se puede construir**: el paso `collectstatic` del `Dockerfile` corre con `DEBUG=False` y sin `CLOUDINARY_*`, y `settings.py` lanza `ImproperlyConfigured` en ese caso (`RUNNING_TESTS` solo exime a `manage.py test`). El despliegue en Render fallaría en el build. | `Dockerfile` líneas 26–31; `settings.py` bloque "Archivos subidos" |
| T2 | **Alta** | **Django 5.0.1** está fuera de soporte de seguridad (inferido por el calendario oficial). Actualizar a 5.2 LTS. nltk 3.8.1 tiene avisos de seguridad publicados (inferido; verificar). | `requirements.txt` |
| T3 | **Alta** | **Secretos en el historial de git**: los commits de 2025 (`266681e` … `b026d79`) tienen `SECRET_KEY` fija y usuario/contraseña de MySQL en `sigmundfiles/settings.py`. No se copian aquí. Hay que darlos por comprometidos, cambiarlos y, si el repo es o fue público, purgar el historial. | `git show b026d79:sigmundfiles/settings.py` |
| T4 | Media | `render.yaml` está desactualizado: no declara `CLOUDINARY_*` (el servicio no arrancaría aunque el build pasara) y mantiene un disco de 1 GB y `MEDIA_ROOT` que ya no hacen falta (el plan `starter` era necesario por el disco). | `render.yaml` |
| T5 | Media | `.env.example` no documenta las variables `CLOUDINARY_*`. | `.env.example` |
| T6 | Media | **Cloudinary trata datos clínicos** (fotos de pacientes, dibujos de sesión, nube con palabras de las notas) fuera del servidor propio: requiere revisar su ubicación de datos, contrato y aviso de privacidad (LFPDPPP) (inferido). | `media_storage.py` |
| T7 | Media | `.env` local contiene `SECRET_KEY`, `DATABASE_URL` con credenciales de PostgreSQL y la API key/secret de Cloudinary. Está bien excluido de git; en producción deben vivir en el panel del hosting. La variable `CLOUDINARY_UPLOAD_PRESET` del `.env` no se usa. | `.env`, `.gitignore` |
| T8 | Media | **Migraciones reiniciadas** el 2026-12-12 (se borraron las antiguas). Una BD creada con la versión de 2025 no puede migrar a esta (inferido). | `git log --diff-filter=D -- '*/migrations/*'` |
| T9 | Media | Borrados en cascada (paciente o psicólogo) **no eliminan los archivos en Cloudinary**: quedarían imágenes clínicas huérfanas (inferido del comportamiento de Django con `FileField`). | `models/*` (`on_delete=CASCADE`) |
| T10 | Media | `HistoricalPsychologist` guarda **copias del hash de contraseña** en cada cambio de perfil. | `accounts/models.py` |
| T11 | Media | Sin **límite de intentos de login**, sin 2FA y sin caducidad de sesión por inactividad (por defecto 2 semanas). | `settings.py` |
| T12 | Media | La nube de palabras se genera **síncronamente** (matplotlib + borrado y subida a Cloudinary) en cada guardado, archivo o restauración de nota, y su resultado no se usa. | `views/notes.py`, `word_cloud_service.py` |
| T13 | Media | Las pruebas crearían la base de pruebas en el servidor de `DATABASE_URL` (hoy, el PostgreSQL remoto) (inferido). | `settings.py`, `.env` |
| T14 | Baja | **Código OCR muerto** (3 archivos) con imports de librerías no instaladas; `trocr_service.py` en realidad usa Tesseract; `ocr_service.py` usa `print` para depurar. | `patients/services/ocr*` |
| T15 | Baja | Cada render genera URLs firmadas nuevas (`expires_at` distinto), así que el navegador no puede cachear las fotos entre páginas; la URL de descarga también lleva la API key (pública, no secreta) (inferido). | `media_storage.py:url` |
| T16 | Baja | `/admin/` habilitado sin modelos registrados. | `admin.py` vacíos |
| T17 | Baja | Validación de imágenes solo por tamaño y `accept`; no se limitan dimensiones ni se quitan metadatos EXIF (p. ej. ubicación de fotos de celular) (inferido). | `forms/patient.py`, `forms/notes.py` |
| T18 | Baja | `Patient.age` y las validaciones usan `date.today()` (hora del servidor, UTC en el contenedor) en vez de `timezone.localdate()`; puede desfasar un día por la noche (inferido). | `models/patient.py`, `forms/*` |
| T19 | Baja | La búsqueda carga todos los nombres del psicólogo en Python (aceptable para cientos; documentado en el código). | `views/patient.py` |
| T20 | Baja | Documentación duplicada (`design/DESIGN.md` vs `static/img/DESIGN.md`), `CLAUDE.md` vacío, `asgi.py` sin uso, imports sobrantes en `patients/models/__init__.py`. | Árbol |
| T21 | Baja | Sin CI ni linters; no se sabe si las ~45 pruebas pasan (no se ejecutaron). | Árbol |
| T22 | Baja | HSTS en 0 y sin `SECURE_SSL_REDIRECT`; la landing promete HTTPS, que depende del hosting. | `settings.py`, `landing.html` |

**Resuelto desde el análisis anterior**: las imágenes subidas ya no dependen del disco del servidor ni se publican sin control: se guardan privadas en Cloudinary y se muestran con URLs firmadas que caducan (antes: no se veían en producción y, en desarrollo, eran públicas).

Puntos fuertes: aislamiento por dueño centralizado, con una prueba que obliga a todas las vistas a usarlo; avisos sin datos clínicos; logout solo por POST; correo normalizado; formularios accesibles y validados en servidor; borrado lógico de notas; nombres de archivo aleatorios; `.env` fuera de git; contenedor sin root; las pruebas no salen a internet.

## 13. Recomendaciones para la versión mejorada

### Conservar (lógica de negocio valiosa)
- **Aislamiento por psicólogo** (`permissions.py` + `test_isolation.py`) como regla de arquitectura.
- **Alta progresiva** (4 datos obligatorios) y **completitud del expediente** como invitación, no bloqueo.
- **Notas no destructivas** (archivar/restaurar) y **auditoría** de cambios.
- **Escala Nunca / Pasado / Presente** con guardado parcial.
- Familia como registros individuales, guardados en transacción.
- **Almacenamiento privado** con nombres aleatorios y URLs firmadas que caducan (`media_storage.py`).
- Borrador en `sessionStorage`, dictado con consentimiento y reglas de privacidad del DESIGN.md.
- Sistema de diseño (`design/DESIGN.md`, tokens CSS), accesibilidad, configuración por entorno, Docker y pruebas.

### Prioridad Alta
1. **Arreglar el build de Docker** (T1): que `collectstatic` no exija Cloudinary (p. ej. variable que lo exima o valores ficticios en el build), y **actualizar `render.yaml` y `.env.example`** con `CLOUDINARY_*`; quitar el disco (T4, T5).
2. **Actualizar Django a 5.2 LTS** y revisar dependencias (T2).
3. **Cambiar `SECRET_KEY` y credenciales** expuestas en el historial; decidir si purgarlo (T3).
4. **Baja/archivo de pacientes** que también limpie sus archivos en Cloudinary (U1, T9).
5. **Recuperación de contraseña** por correo (U2).
6. Definir el **plan de migración de datos** desde la versión 2025 si hay datos reales (T8).
7. Validar el uso de Cloudinary con datos clínicos (región, contrato, aviso de privacidad) (T6).

### Prioridad Media
8. **Exportar/imprimir** expediente y notas en PDF (U3).
9. **Pantalla de historial de cambios** (U4).
10. Límite de intentos de login, 2FA opcional y caducidad de sesión; excluir `password` del historial (T10, T11).
11. Decidir la **nube de palabras**: mostrarla y generarla en segundo plano, o eliminarla junto con nltk/wordcloud/matplotlib (U5, U14, T12).
12. Historial médico **configurable**, con opción "sin respuesta" (U6, U7).
13. Notas con plantillas o campos opcionales y truncado en la lista (U10, U12).
14. Permitir corregir la cédula; quitar EXIF de las imágenes (U8, T17).
15. CI con pruebas y linters, con base de pruebas local (T13, T21); usar `timezone.localdate()` (T18).

### Prioridad Baja
16. **Eliminar** el código OCR muerto o, si el OCR es objetivo de producto, rediseñarlo como servicio aparte (T14).
17. Limpiar `static/img/DESIGN.md`, imports sobrantes, `asgi.py`; desactivar `/admin/` o registrar modelos con permisos estrictos (T16, T20).
18. Reutilizar URLs firmadas durante su vigencia para permitir caché del navegador (T15).
19. Funciones nuevas a valorar: agenda, motivo de consulta, diagnóstico, plan de tratamiento (U9).
20. HSTS y redirección HTTPS explícita (T22).

## 14. Preguntas abiertas

1. **¿Hay datos reales?** ¿Existe una base de la versión 2025 (MySQL) o de la actual (PostgreSQL), o imágenes ya subidas a Cloudinary, con pacientes reales?
2. **¿Está desplegado hoy?** ¿En Render u otro hosting, con qué dominio? Con el `Dockerfile` actual el build fallaría (T1).
3. **¿El repositorio es o fue público?** Decide si los secretos del historial requieren purga además de cambiarlos.
4. **Cloudinary**: ¿es la decisión definitiva para guardar datos clínicos? ¿Qué plan y región de datos tienen?
5. **Usuarios**: ¿un psicólogo por cuenta, o clínicas con varios psicólogos, asistentes o supervisores que compartan pacientes?
6. **Población**: ¿atienden sobre todo a niños y adolescentes? ¿Las preguntas del historial deben ser configurables?
7. **OCR** de notas escritas a mano: ¿sigue siendo objetivo o se elimina?
8. **Nube de palabras**: ¿qué uso clínico se esperaba? ¿Se muestra o se elimina?
9. **Marco legal**: ¿deben cumplir la NOM-004-SSA3-2012 (expediente clínico) y la LFPDPPP? Define conservación, aviso de privacidad, consentimiento, firma y exportación.
10. **Bajas**: ¿qué pasa con el expediente al dar de baja a un paciente o cerrar una cuenta (conservar N años, anonimizar, exportar)?
11. **Correo**: ¿qué servicio de email pueden usar?
12. **Dictado**: ¿es aceptable que el audio vaya a Google o Microsoft, o se requiere transcripción privada?
13. **Nombre**: ¿"SigmundFiles" es definitivo? (en 2025 era "KleinNotes").
14. **Alcance**: ¿la versión mejorada debe incluir agenda, cobros, diagnóstico (CIE/DSM) o reportes?
15. ¿Autorizas ejecutar las pruebas en local con `DATABASE_URL=sqlite:///` temporal (sin tocar el PostgreSQL remoto ni Cloudinary) para confirmar el estado real?
