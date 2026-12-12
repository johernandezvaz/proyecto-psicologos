# Análisis del sistema existente — SigmundFiles

> Fecha: 2026-12-12 · Rama `main`, commit `3013504` ("Flujos principales").
> Alcance: análisis **solo lectura**. No se ejecutó el sistema, ni las pruebas, ni migraciones, ni instalaciones.
> Este archivo **reemplaza** la versión anterior de este documento (commit `3074f3f`, que describía el código de mayo de 2025, antes del rediseño del 12-dic-2026). La versión anterior sigue en el historial de git.
>
> Convención: lo que no lleva marca se verificó leyendo el código. **(inferido)** = deducción no comprobada ejecutando. **(no determinable)** = no se puede saber con los archivos disponibles.

---

## 1. Resumen ejecutivo

- **SigmundFiles** es una aplicación web Django para **psicólogos en consulta privada** (México: `es-mx`, zona `America/Mexico_City`, "cédula profesional").
- Cada psicólogo crea su cuenta con correo y cédula; es el usuario de autenticación y **solo ve a sus propios pacientes** (aislamiento centralizado en `patients/permissions.py` y cubierto por pruebas).
- Por paciente lleva un **expediente**: datos personales y foto, **historial médico fijo de 9 preguntas** (Nunca / Pasado / Presente), familia (padres o tutores, hermanos, personas del hogar) y **notas de sesión**.
- Las notas se escriben o se **dictan por voz** (Web Speech API del navegador), guardan borrador local, admiten una imagen y **no se borran: se archivan y restauran**.
- Todo cambio en pacientes, familia, historial y notas queda **auditado** con `django-simple-history`, pero no hay pantalla para consultarlo.
- Al guardar una nota se recalcula una **nube de palabras** por paciente (NLTK + wordcloud), que **ninguna pantalla muestra**.
- Hay código de **OCR** (TrOCR y Tesseract) **sin conectar** y cuyas dependencias ya no están en `requirements.txt`.
- Propósito de negocio (inferido): sustituir el expediente en papel y reducir el tiempo de captura entre sesiones.
- Estado: rediseño reciente y coherente (accesibilidad, privacidad, pruebas). Los huecos principales son de producto (sin borrar/dar de baja pacientes, sin recuperación de contraseña, sin exportar/imprimir) y de despliegue (los archivos subidos **no se sirven en producción**, ver §12).

## 2. Stack tecnológico

| Capa | Tecnología | Versión (fuente) | Notas |
|---|---|---|---|
| Lenguaje | Python | 3.12 (`Dockerfile`: `python:3.12-slim`) | No hay `.python-version`. En 2025 se usó 3.13 (inferido por `.pyc` borrados en `c4f39b0`) |
| Framework web | Django | 5.0.1 (`requirements.txt`) | Rama 5.0 sin soporte de seguridad desde abril 2025 (inferido por calendario de Django). Migraciones generadas con 5.0.1 |
| Auditoría | django-simple-history | 3.4.0 | `HistoricalRecords` en Psychologist, Patient, Parent, Sibling, HouseholdMember, MedicalHistory, Note |
| Imágenes | Pillow | 11.2.1 | `ImageField` de foto, imagen de nota y nube |
| Configuración | python-dotenv 1.0.0, dj-database-url 2.3.0 | requirements | `.env` cargado en `settings.py` |
| Base de datos | PostgreSQL vía `psycopg[binary]` 3.3.10 | requirements | Cualquier motor por `DATABASE_URL`; también acepta `sqlite:///` |
| Estáticos | WhiteNoise 6.8.2 | requirements | `CompressedManifestStaticFilesStorage` tolerante (`sigmundfiles/storage.py`) |
| Servidor | Gunicorn 23.0.0 | requirements, `Dockerfile` | |
| NLP / nube | nltk 3.8.1, wordcloud 1.9.4, matplotlib 3.8.2, numpy 1.26.4 | requirements | Datos `punkt` y `stopwords` descargados en la imagen |
| OCR (sin uso) | transformers, torch, opencv, pytesseract | **no** están en requirements | El código en `patients/services/ocr*` fallaría al importarse |
| Frontend | Plantillas Django + CSS propio (tokens) + JS vanilla | `static/` | Sin build ni framework JS. Fuentes Inter y Newsreader autoalojadas (`static/fonts`) |
| Navegador | Web Speech API (`SpeechRecognition`, `es-MX`) | `static/js/patients/note-editor.js` | Solo Chrome/Edge/Safari con soporte; el audio va a Google/Microsoft |
| Contenedor / hosting | Docker + Render (Blueprint) | `Dockerfile`, `render.yaml` | Plan `starter`, disco persistente de 1 GB para media |

## 3. Mapa de archivos

Leyenda: ✅ Esencial · ⚙️ Configuración / soporte · ❓ Posiblemente sin uso / muerto / duplicado

```
proyecto-psicologos/
├── manage.py                         ✅ CLI de Django
├── requirements.txt                  ✅ Dependencias fijadas
├── .env                              ⚙️ NO versionado (.gitignore). Contiene SECRET_KEY y DATABASE_URL (PostgreSQL con credenciales). Ver §12
├── .env.example                      ⚙️ Plantilla documentada de variables
├── .gitignore / .dockerignore        ⚙️ Excluyen .env, db.sqlite3, media, staticfiles, docs, design
├── .gitattributes                    ⚙️
├── Dockerfile                        ⚙️ Imagen de producción (pip, NLTK, collectstatic, usuario sin privilegios)
├── docker/entrypoint.sh              ⚙️ Aplica migraciones (RUN_MIGRATIONS) y lanza Gunicorn
├── render.yaml                       ⚙️ Blueprint de Render (servicio web + disco /var/data)
├── db.sqlite3                        ❓ Local, no versionado; settings ya no lo usa salvo DATABASE_URL=sqlite
├── CLAUDE.md                         ❓ Vacío (0 bytes)
│
├── sigmundfiles/                     ✅ Proyecto Django
│   ├── settings.py                   ✅ Config por variables de entorno; exige SECRET_KEY y DATABASE_URL
│   ├── urls.py                       ✅ '', admin/, accounts/, patients/ + media (solo con DEBUG)
│   ├── storage.py                    ⚙️ Storage de estáticos que no tumba la página si falta un archivo
│   ├── wsgi.py                       ✅ Entrada WSGI (Gunicorn)
│   └── asgi.py                       ❓ Generado por Django, no se usa
│
├── accounts/                         ✅ Psicólogos: registro, login, perfil, dashboard
│   ├── models.py                     ✅ Psychologist (AbstractUser, login por email)
│   ├── urls.py                       ✅ login, logout, register, profile, profile/edit, profile/password, dashboard
│   ├── views/auth.py                 ✅ LoginView, LogoutView (solo POST), RegisterView, ErrorSummaryMixin
│   ├── views/profile.py              ✅ DashboardView, ProfileView, ProfileEditView, PasswordChangeView
│   ├── views/landing.py              ✅ LandingView (portada pública)
│   ├── views/__init__.py             ⚙️ Reexporta vistas (omite PasswordChangeView; no afecta, urls importa el módulo)
│   ├── forms/auth.py                 ✅ LoginForm (email sin mayúsculas), PsychologistRegistrationForm
│   ├── forms/profile.py              ✅ ProfileEditForm, PasswordForm
│   ├── context_processors.py         ✅ nav_section para marcar el menú activo
│   ├── migrations/0001_initial.py    ✅ Psychologist + HistoricalPsychologist
│   ├── admin.py                      ❓ Vacío: ningún modelo registrado en /admin/
│   └── tests/test_auth.py            ⚙️ 4 pruebas de acceso
│
├── patients/                         ✅ Expediente clínico
│   ├── models/patient.py             ✅ Patient
│   ├── models/family.py              ✅ Parent, Sibling, HouseholdMember
│   ├── models/medical.py             ✅ MedicalHistory (9 campos N/P/A)
│   ├── models/notes.py               ✅ Note (archivable) y WordCloud
│   ├── models/__init__.py            ✅ Reexporta modelos (con imports sobrantes de models/simple_history)
│   ├── constants.py                  ✅ MEDICAL_HISTORY_QUESTIONS (textos de las 9 preguntas)
│   ├── permissions.py                ✅ PsychologistScopedMixin, scope_to, OWNER_PATHS (aislamiento)
│   ├── urls.py                       ✅ Rutas de pacientes y notas
│   ├── views/patient.py              ✅ Lista+búsqueda, alta, expediente con pestañas, edición por secciones
│   ├── views/notes.py                ✅ Crear, editar, archivar, restaurar nota
│   ├── forms/base.py                 ✅ AccessibleFormMixin, error_entries, DateInput
│   ├── forms/patient.py              ✅ PatientForm (foto ≤5 MB, validación de fecha)
│   ├── forms/medical.py              ✅ MedicalHistoryForm (guardado parcial)
│   ├── forms/family.py               ✅ Formsets de familiares (FAMILY_GROUPS)
│   ├── forms/notes.py                ✅ NoteForm (imagen ≤8 MB, duración 1–600)
│   ├── services/word_cloud_service.py ✅ refresh_word_cloud (se llama en cada cambio de nota) — su resultado no se muestra
│   ├── services/text_analysis_service.py ✅ Tokeniza y genera PNG (usado por la nube)
│   ├── services/ocr_service.py       ❓ OCR con TrOCR (transformers/torch). Sin uso; dependencias no instaladas
│   ├── services/ocr/trocr_service.py ❓ OCR con Tesseract + OpenCV (el nombre dice TrOCR). Sin uso
│   ├── services/ocr/error_handler.py ❓ Mensajes de error de OCR. Sin uso
│   ├── templatetags/patient_extras.py ⚙️ Filtros get_choice_display, years_since
│   ├── migrations/0001…0004          ✅ Esquema (reiniciado el 2026-12-12; ver §12)
│   ├── admin.py                      ❓ Vacío
│   └── tests/                        ⚙️ factories, test_flows (≈15 pruebas), test_isolation (≈20 pruebas)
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
│   ├── css/ (tokens, base, components/, patients/, …)  ✅ Todos referenciados
│   ├── js/app-shell.js, auth.js, patients/patient-form.js, patients/note-editor.js  ✅
│   ├── fonts/                        ✅ Inter y Newsreader (+ licencias OFL)
│   ├── img/brand/                    ✅ Logo, favicons, iconos del manifest
│   │   ├── favicon-32.png            ❓ Sin referencias
│   │   └── logo-mono.svg             ❓ Sin referencias (documentado para impresión)
│   ├── img/empty/patients.svg        ✅ Ilustración de estado vacío
│   ├── img/DESIGN.md                 ❓ Duplicado (difiere ligeramente) de design/DESIGN.md; en dev sería público vía /static/
│   └── site.webmanifest              ⚙️ PWA mínima (sin service worker)
│
├── design/DESIGN.md                  ⚙️ Sistema de diseño (marca, tokens, componentes, reglas de privacidad)
└── docs/ANALISIS_SISTEMA.md          ⚙️ Este documento
```

## 4. Arquitectura

Monolito Django clásico, renderizado en servidor (MPA), sin API ni frontend separado. JavaScript solo como mejora progresiva: todo funciona sin JS salvo agregar familiares y el dictado.

Capas:

1. **Presentación**: plantillas Django + CSS por componentes + JS vanilla por pantalla.
2. **Vistas** (class-based views): `accounts.views.*`, `patients.views.*`. Toda vista clínica hereda `PsychologistScopedMixin` (exige login y filtra por dueño; lo ajeno responde 404).
3. **Formularios**: validación y reglas de negocio de entrada (`forms/`), con `AccessibleFormMixin` para estilo y accesibilidad.
4. **Servicios**: nube de palabras (síncrona, dentro de la petición). OCR sin conectar.
5. **Modelos / ORM**: `accounts.Psychologist`, `patients.*` + tablas `Historical*` de simple-history.
6. **Infraestructura**: PostgreSQL, sistema de archivos (`MEDIA_ROOT`) para imágenes, WhiteNoise para estáticos, Gunicorn en Docker sobre Render.

```mermaid
flowchart LR
    subgraph Navegador
        UI[Plantillas HTML + CSS]
        JS[JS: app-shell, auth,<br/>patient-form, note-editor]
        SR[Web Speech API]
    end
    SR -. audio .-> EXT[(Google / Microsoft<br/>reconocimiento de voz)]
    JS --> SR
    UI -- HTTP/HTML forms --> GUN[Gunicorn]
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
        OCR[[services/ocr*<br/>sin conectar]]:::dead
    end
    ORM --> DB[(PostgreSQL)]
    FRM --> MEDIA[(MEDIA_ROOT<br/>fotos, imágenes, nubes)]
    WCS --> MEDIA
    classDef dead stroke-dasharray: 5 5,opacity:0.6
```

## 5. Funcionalidades

| # | Funcionalidad | Archivos | Entradas | Salidas | Reglas de negocio |
|---|---|---|---|---|---|
| F1 | Portada pública | `accounts/views/landing.py`, `templates/landing.html` | — | HTML | Solo promete lo que existe (comentario en plantilla). Si hay sesión, el CTA va al dashboard |
| F2 | Registro de psicólogo | `accounts/views/auth.py` (RegisterView), `accounts/forms/auth.py` | Nombre(s), apellidos, correo, cédula, institución (opc.), contraseña ×2 | Cuenta creada, sesión iniciada, redirige a dashboard | Correo normalizado a minúsculas y único (sin distinguir mayúsculas). Cédula única (iexact). `username` = correo. Validadores de contraseña de Django. Usuario con sesión es redirigido |
| F3 | Inicio de sesión | `LoginView`, `LoginForm` | Correo, contraseña | Sesión; redirige a `dashboard` o `next` | Correo sin distinguir mayúsculas. Mensajes genéricos. Con sesión, redirige |
| F4 | Cerrar sesión | `LogoutView` | POST | Redirige a login con aviso | Solo POST (GET no cierra) |
| F5 | Dashboard | `DashboardView`, `accounts/dashboard.html` | — | Saludo por hora, nº pacientes, notas últimos 7 días (por `created_at`), fecha de última nota, 6 pacientes recientes, 5 últimas notas | Solo datos propios; excluye notas archivadas. Sin pacientes muestra estado vacío con CTA |
| F6 | Perfil | `ProfileView`, `ProfileEditView`, `PasswordChangeView` | Nombre, apellidos, correo, institución / contraseñas | Datos actualizados | Correo único; `username` sigue al correo. **La cédula no se puede editar**. Cambio de contraseña mantiene esta sesión y cierra las demás |
| F7 | Lista y búsqueda de pacientes | `PatientListView`, `patient_list.html` | `q` (≤100 caracteres), `page` | Tarjetas paginadas (24), orden por apellido | Búsqueda por todas las palabras en nombre+apellido sin acentos ni mayúsculas (filtrado en Python). Distingue "sin pacientes" de "sin resultados" |
| F8 | Alta de paciente | `PatientCreateView`, `PatientForm`, `patient_form.html`, `form/personal.html` | Foto (opc.), nombre, apellidos, nacimiento, género + opcionales (teléfono, correo, dirección, lugar de nacimiento, escolaridad, estado civil, religión, acude por voluntad propia) | Paciente asignado al usuario; redirige al expediente | Obligatorios: nombre, apellidos, nacimiento, género. Nacimiento no futuro y ≤120 años. Foto ≤5 MB (JPG/PNG/WebP por `accept`). El dueño siempre es el usuario en sesión |
| F9 | Expediente con pestañas | `PatientDetailView`, `patient_detail.html`, `record/*.html` | `?seccion=resumen|datos|historial|familia|notas`, `archivadas=1` | Resumen (última nota, antecedentes "Presente", % completo, datos clave), datos, historial, familia, notas | Completitud = 4 bloques (básicos siempre + contacto [teléfono y dirección] + historial + familia). Pestaña desconocida → resumen |
| F10 | Edición por secciones | `PatientUpdateView` | `?seccion=datos|historial|familia` + formulario | Cambios guardados; vuelve a la pestaña | Cada sección se guarda por separado. Historial: se permite guardar parcial; no se crea registro si no hay ninguna respuesta. Familia: formsets transaccionales (`atomic`); un error no guarda nada; fecha de nacimiento de familiar opcional y no futura. Quitar foto con casilla |
| F11 | Historial médico | `MedicalHistory`, `constants.py`, `forms/medical.py` | 9 respuestas N/P/A | Registro 1:1 con paciente | Preguntas fijas en código; respuesta vacía = sin capturar |
| F12 | Familia | `forms/family.py`, `form/family*.html`, `patient-form.js` | Padres/tutores (nombre, nacimiento, escolaridad, ocupación, antecedentes), hermanos (+ adicciones), hogar (nombre, parentesco, antecedentes médicos) | Registros por paciente | Altas/bajas una por una con "Deshacer". No se puede tocar un familiar de otro paciente (probado) |
| F13 | Crear nota | `NoteCreateView`, `NoteForm`, `notes/form.html`, `note-editor.js` | Fecha de sesión (por defecto hoy), duración (opc.), contenido, imagen (opc.) | Nota guardada, nube recalculada, vuelve a pestaña Notas | Fecha no futura; duración 1–600; contenido no vacío (se recorta); imagen ≤8 MB. Aviso sin datos clínicos |
| F14 | Editar nota | `NoteUpdateView` | Igual que F13 + quitar imagen | Nota actualizada; muestra nº de revisiones | Solo notas activas. "Editada" si `updated_at − created_at > 60 s` |
| F15 | Archivar / restaurar nota | `NoteArchiveView`, `NoteRestoreView`, `notes/archive.html` | Confirmación (POST) | `archived_at` puesto/quitado, nube recalculada | No existe borrado físico. Archivar no cuenta como edición (`update_fields`) |
| F16 | Dictado por voz | `note-editor.js`, diálogo en `notes/form.html` | Voz | Texto agregado al final de la nota | Requiere consentimiento (guardado en `localStorage`, solo "yes"). Sin soporte, botón deshabilitado con explicación |
| F17 | Borrador local | `note-editor.js` | Escritura | Borrador en `sessionStorage` por paciente/nota; aviso al salir con cambios | Se borra al cerrar la pestaña o al enviar |
| F18 | Nube de palabras | `word_cloud_service.py`, `text_analysis_service.py`, modelo `WordCloud` | Contenido de notas activas | PNG en `media/word_clouds/` + frecuencias JSON | Una por paciente; se rehace completa en cada cambio; si falla, se registra y la nota se guarda igual. **No se muestra en ninguna pantalla** |
| F19 | Auditoría | `simple_history` en modelos + `HistoryRequestMiddleware` | Automático | Tablas `Historical*` con usuario y fecha | Solo se muestra el conteo de revisiones de una nota |
| F20 | Admin de Django | `/admin/` | — | — | Activo pero sin modelos registrados (solo vería Grupos) (inferido) |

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
        V-->>B: Formulario + resumen de errores con enlaces a cada campo
    else válido
        F->>DB: INSERT Psychologist (+ histórico)
        V->>V: login()
        V-->>B: 302 /accounts/ (dashboard) + "Cuenta creada"
    end
    Note over P,DB: Login: POST /accounts/login/ → correo normalizado → authenticate → 302 dashboard
```

### 6.2 Alta de paciente y completado del expediente

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant B as Navegador
    participant C as PatientCreateView
    participant U as PatientUpdateView
    participant DB as PostgreSQL
    participant M as MEDIA_ROOT
    P->>B: "Nuevo paciente"
    B->>C: GET /patients/create/
    P->>B: 4 datos obligatorios (+ foto opcional)
    B->>C: POST multipart
    C->>C: PatientForm válido; psychologist = request.user
    C->>M: guarda foto en patient_photos/
    C->>DB: INSERT Patient (+ histórico)
    C-->>B: 302 /patients/<id>/ (Resumen, completitud 25–50 %)
    P->>B: "Editar datos" → pestaña Historial
    B->>U: GET /patients/<id>/edit/?seccion=historial
    B->>U: POST respuestas N/P/A (pueden ser parciales)
    U->>DB: INSERT/UPDATE MedicalHistory
    U-->>B: 302 expediente ?seccion=historial
    P->>B: Pestaña Familia: agrega/quita filas (JS)
    B->>U: POST 3 formsets
    U->>DB: transaction.atomic: guarda los 3 formsets
    U-->>B: 302 expediente ?seccion=familia
```

### 6.3 Nota de sesión (escribir o dictar)

```mermaid
sequenceDiagram
    actor P as Psicólogo
    participant B as Navegador (note-editor.js)
    participant S as Servicio de voz externo
    participant V as NoteCreateView
    participant W as WordCloudService
    participant DB as PostgreSQL
    participant M as MEDIA_ROOT
    P->>B: Expediente → "Nueva nota"
    B->>V: GET /patients/<id>/notes/create/ (404 si no es suyo)
    B->>B: ¿Borrador en sessionStorage? → ofrecer recuperar
    opt Dictado
        P->>B: "Dictar" (primera vez: diálogo de consentimiento)
        B->>S: audio
        S-->>B: texto final → se agrega a la nota
    end
    B->>B: autoguardado de borrador cada 800 ms
    P->>B: "Guardar nota"
    B->>V: POST multipart
    V->>V: NoteForm válido (fecha, duración, contenido, imagen)
    V->>M: imagen en notes_images/
    V->>DB: INSERT Note (+ histórico)
    V->>W: refresh_word_cloud(paciente) (síncrono)
    W->>DB: lee notas activas
    W->>M: reescribe word_clouds/wordcloud_<id>.png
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

Dashboard (pacientes recientes / últimas notas) → o Pacientes → búsqueda `?q=` (sin acentos) → tarjeta → Expediente (Resumen: última nota y antecedentes presentes) → pestaña Notas. Todas las consultas pasan por `scope_to(user, …)`.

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
        datetime updated_at
    }
    PATIENT {
        bigint id PK
        bigint psychologist_id FK
        image photo "patient_photos/"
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
        image image "notes_images/"
        datetime created_at
        datetime updated_at
        datetime archived_at "NULL = activa"
    }
    WORD_CLOUD {
        bigint id PK
        bigint patient_id FK "nullable"
        string cloud_type "solo 'individual'"
        image image "word_clouds/"
        json data "frecuencias"
        datetime created_at
        datetime updated_at
    }
```

Además, cada modelo con `history = HistoricalRecords()` (todos salvo WordCloud) tiene su tabla `Historical<Modelo>` con copia completa de la fila por cambio, `history_date`, `history_type` (+/~/-) y `history_user` (FK a Psychologist). Incluye `HistoricalPsychologist`, que **copia también el hash de contraseña** en cada cambio.

Flujo de datos:
- **Entrada**: solo formularios web (no hay importación CSV/Excel, ni API).
- **Persistencia**: PostgreSQL (o el motor de `DATABASE_URL`); archivos en `MEDIA_ROOT` (`patient_photos/`, `notes_images/`, `word_clouds/`).
- **Salida**: solo HTML. No hay exportación, impresión dedicada, PDF ni reportes.
- **Externo**: el audio del dictado va del navegador al servicio de voz del proveedor del navegador; el servidor nunca lo recibe.
- Borrado: borrar un psicólogo o paciente borra en cascada todo lo clínico (solo posible por shell/BD; no hay UI).

## 8. Interfaz de usuario

| Pantalla | URL | Plantilla | Qué se puede hacer |
|---|---|---|---|
| Portada | `/` | `landing.html` | Leer funciones y seguridad; Crear cuenta / Ir a mi consultorio |
| Iniciar sesión | `/accounts/login/` | `accounts/login.html` | Entrar con correo; mostrar contraseña; ir a registro. **Sin "olvidé mi contraseña"** |
| Registro | `/accounts/register/` | `accounts/register.html` | Crear cuenta |
| Inicio (dashboard) | `/accounts/` | `accounts/dashboard.html` | Ver resumen, pacientes recientes, últimas notas; Nuevo paciente |
| Pacientes | `/patients/` | `patients/patient_list.html` | Buscar, paginar, abrir expediente, Nuevo paciente |
| Nuevo paciente | `/patients/create/` | `patients/patient_form.html` + `form/personal.html` | Alta mínima con foto |
| Expediente | `/patients/<id>/?seccion=…` | `patient_detail.html` + `record/*` | 5 pestañas; Editar datos; Nueva nota; ver notas archivadas; restaurar |
| Editar expediente | `/patients/<id>/edit/?seccion=datos|historial|familia` | `patient_form.html` + `form/*` | Editar cada sección por separado |
| Nota (nueva / editar) | `/patients/<id>/notes/create/`, `/patients/notes/<id>/edit/` | `notes/form.html` | Escribir, dictar, adjuntar imagen, borrador, archivar |
| Confirmar archivo | `/patients/notes/<id>/archive/` | `notes/archive.html` | Confirmar o cancelar |
| `/patients/<id>/notes/` | — | — | Solo redirige a la pestaña Notas |
| Perfil | `/accounts/profile/` | `accounts/profile.html` | Ver datos y conteos; ir a editar / cambiar contraseña |
| Editar perfil / contraseña | `/accounts/profile/edit/`, `/accounts/profile/password/` | `profile_edit.html`, `password_change.html` | Actualizar |
| Errores | — | `400/403/403_csrf/404/500.html` | Mensaje y vuelta |

Navegación: sidebar fijo (drawer en móvil) con **Inicio · Pacientes · Perfil · Cerrar sesión**; migas de pan en pantallas de pacientes y notas; pestañas por URL (`?seccion=`), así que el botón Atrás funciona. Accesibilidad cuidada: skip-link, `aria-current`, resumen de errores enfocado, `aria-describedby`, `prefers-reduced-motion`. Los títulos de pestaña del navegador no incluyen nombres de pacientes (regla de privacidad del DESIGN.md).

## 9. Integraciones externas

| Integración | Dónde | Estado |
|---|---|---|
| Reconocimiento de voz del navegador (Google en Chrome, Microsoft en Edge) | `note-editor.js` | Activa, con consentimiento explícito |
| PostgreSQL gestionado | `DATABASE_URL` | Activa. Proveedor concreto (no determinable; `.env` local apunta a un servidor `postgres://`) |
| Render.com | `render.yaml` | Configurado (no se sabe si está desplegado — no determinable) |
| Datos NLTK (`punkt`, `stopwords`) | `Dockerfile` | Descargados en build; en local hay que descargarlos a mano |
| Hugging Face (modelo `microsoft/trocr-base-handwritten`) | `services/ocr_service.py` | Sin uso |
| Tesseract | `services/ocr/trocr_service.py` | Sin uso (requiere binario del sistema) |
| Correo electrónico | — | **No existe** (no hay `EMAIL_*`, ni recuperación de contraseña, ni notificaciones) |
| Impresoras / hardware | — | No existe (solo micrófono vía navegador) |

## 10. Configuración y despliegue

**Variables de entorno** (`settings.py`, `.env.example`, `Dockerfile`):

| Variable | Obligatoria | Uso |
|---|---|---|
| `SECRET_KEY` | Sí (falla al arrancar sin ella) | Firma de sesiones/CSRF |
| `DATABASE_URL` | Sí (falla al arrancar sin ella) | Conexión BD (`postgres://…` o `sqlite:///db.sqlite3`) |
| `DEBUG` | No (default False) | Con True: hosts locales y servir `/media/` |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | En producción | Lista separada por comas |
| `RENDER_EXTERNAL_HOSTNAME` | Auto en Render | Se añade a hosts y orígenes CSRF |
| `MEDIA_ROOT` | No | Carpeta de subidas (Render: `/var/data/media`) |
| `SECURE_HSTS_SECONDS` | No (0) | HSTS |
| `LOG_LEVEL` | No (INFO) | Logging a consola |
| `PORT`, `WEB_CONCURRENCY`, `GUNICORN_TIMEOUT`, `RUN_MIGRATIONS` | No | Contenedor |
| `NLTK_DATA`, `MPLCONFIGDIR` | Fijadas en Dockerfile | Datos NLTK y caché de matplotlib |

**Puerto**: 8000 (contenedor). En local, `runserver` (8000 por defecto).

**Instalación desde cero (local, inferido de los archivos; no se ejecutó)**:
1. Python 3.12, `python -m venv .venv` y `pip install -r requirements.txt`.
2. `python -m nltk.downloader punkt stopwords`.
3. Copiar `.env.example` a `.env`; poner `SECRET_KEY`, `DATABASE_URL` (p. ej. `sqlite:///db.sqlite3`) y `DEBUG=True`.
4. `python manage.py migrate` y `python manage.py runserver`.
5. Pruebas: `python manage.py test` (usan media temporal y simulan la nube de palabras).

**Producción**: `Dockerfile` (collectstatic en build, migraciones en `entrypoint.sh`, Gunicorn) + `render.yaml` (plan starter, disco de 1 GB en `/var/data`, `DEBUG=False`, `SECRET_KEY` generada). Seguridad con `DEBUG=False`: cookies seguras, `SECURE_PROXY_SSL_HEADER`, nosniff, referrer same-origin; **no** hay `SECURE_SSL_REDIRECT` (Render ya fuerza HTTPS, inferido). No hay CI.

## 11. Requisitos mínimos para funcionar

- **Archivos**: `manage.py`, `sigmundfiles/` (settings, urls, wsgi, storage), `accounts/` y `patients/` (modelos, vistas, formularios, urls, permissions, constants, migraciones, templatetags, services de nube y análisis de texto), `templates/`, `static/` (sin `img/DESIGN.md`), `requirements.txt`.
- **Dependencias**: Django, django-simple-history, Pillow, python-dotenv, dj-database-url, psycopg (si es PostgreSQL), whitenoise; nltk, wordcloud, matplotlib, numpy (importados al cargar `patients/views/notes.py`: sin ellos **no arranca** ninguna URL).
- **Datos NLTK** `punkt` y `stopwords`: sin ellos el sistema arranca, pero la nube falla en silencio (se registra en el log) (inferido de `refresh_word_cloud`).
- **Servicios**: una base de datos accesible vía `DATABASE_URL`; carpeta escribible para `MEDIA_ROOT`.
- **Variables**: `SECRET_KEY` y `DATABASE_URL` (y `ALLOWED_HOSTS` si `DEBUG=False`).
- Producción además: gunicorn y un mecanismo para **servir `/media/`** (hoy no existe, ver §12).

## 12. Problemas detectados

### 12.1 Usabilidad

| ID | Problema | Evidencia |
|---|---|---|
| U1 | **No se puede dar de baja, archivar ni borrar un paciente** (ni corregir un alta duplicada). | No hay vista/URL de borrado o archivo de Patient |
| U2 | **No hay recuperación de contraseña** ("olvidé mi contraseña"); un psicólogo que la olvida queda fuera. | `login.html`, sin `EMAIL_*` en settings |
| U3 | No se puede **exportar ni imprimir** el expediente ni las notas (requisito habitual de expediente clínico) (inferido). | Sin vistas de exportación |
| U4 | El **historial de cambios** existe pero no se puede consultar; solo se ve "N revisiones" en una nota. | `NoteUpdateView.revisions` |
| U5 | La **nube de palabras** se calcula pero no se muestra; el usuario no obtiene nada de ella. | `grep` sin resultados en `templates/` |
| U6 | En el historial médico, una respuesta marcada **no se puede volver a "sin respuesta"** (radios sin opción vacía) (inferido). | `forms/medical.py` quita la opción vacía |
| U7 | Las **preguntas médicas son fijas** y orientadas a población infantil (convulsiones febriles, catarros); no se pueden personalizar ni agregar. | `constants.py` |
| U8 | La **cédula profesional no se puede editar** desde el perfil; un error al registrarse no tiene arreglo para el usuario. | `ProfileEditForm.fields` |
| U9 | No hay **agenda/citas, motivo de consulta, diagnóstico ni plan de tratamiento**; el expediente es solo datos + notas (inferido como hueco funcional). | Modelos |
| U10 | La lista de notas muestra el **contenido completo** de cada nota (sin truncar) en la pestaña Notas (inferido: puede quedar muy larga). | `record/notes.html` usa `{{ note.content }}` |
| U11 | Dictado solo agrega al final del texto, no en la posición del cursor; solo navegadores con Web Speech API. | `note-editor.js` |
| U12 | Notas solo en texto plano (sin formato, plantillas tipo SOAP ni campos estructurados) (inferido). | `Note.content` TextField |
| U13 | Agregar familiares requiere JavaScript (sin JS no hay filas vacías: `extra=0`). | `forms/family.py`, comentario en `patient-form.js` |

### 12.2 Técnicos y de seguridad

| ID | Severidad | Problema | Evidencia |
|---|---|---|---|
| T1 | **Alta** | **Archivos subidos no se sirven en producción**: `static(MEDIA_URL…)` solo funciona con `DEBUG=True` y WhiteNoise no sirve media. Con `DEBUG=False`, fotos de pacientes e imágenes de notas darán 404 (inferido de la documentación de Django). | `sigmundfiles/urls.py`, `render.yaml` |
| T2 | **Alta** | Si se sirvieran como en desarrollo, las imágenes clínicas serían **públicas para quien tenga la URL** (sin comprobar sesión ni dueño). Hace falta una vista protegida o almacenamiento privado con URLs firmadas. | `sigmundfiles/urls.py` |
| T3 | **Alta** | **Django 5.0.1** está fuera de soporte de seguridad (inferido por el calendario oficial) y tiene parches posteriores no aplicados. Actualizar a 5.2 LTS. nltk 3.8.1 también tiene avisos de seguridad conocidos (inferido; verificar). | `requirements.txt` |
| T4 | **Alta** | **Secretos en el historial de git**: commits antiguos (`266681e`…`b026d79`) tienen `SECRET_KEY` fija y usuario/contraseña de MySQL en `sigmundfiles/settings.py`. No se copian aquí. Deben considerarse comprometidos: rotar y, si el repo es o fue público, purgar el historial. | `git show b026d79:sigmundfiles/settings.py` |
| T5 | Media | `.env` local contiene `SECRET_KEY` y `DATABASE_URL` con credenciales de PostgreSQL. Está correctamente ignorado por git, pero conviene confirmar que no se compartió y gestionarlo en el panel del hosting. | `.env`, `.gitignore` |
| T6 | Media | **Migraciones reiniciadas** el 2026-12-12 (se borraron las `0001/0002` antiguas). Una base de datos creada con la versión 2025 no puede migrar a esta (inferido). | `git log --diff-filter=D -- '*/migrations/*'` |
| T7 | Media | Datos clínicos **sin cifrado en reposo** a nivel de aplicación; dependen del proveedor de BD/disco. Sin política de respaldo documentada. | Modelos, `render.yaml` |
| T8 | Media | `HistoricalPsychologist` guarda **copias del hash de contraseña** en cada cambio de perfil. Excluir `password` del historial. | `accounts/models.py` |
| T9 | Media | Sin **límite de intentos de login** ni bloqueo (fuerza bruta), sin 2FA, sin caducidad de sesión configurada (por defecto 2 semanas). | `settings.py` |
| T10 | Media | La nube de palabras se genera **síncronamente** con matplotlib dentro de la petición de guardar nota (más lento a medida que crece el expediente) y su resultado no se usa. | `views/notes.py`, `word_cloud_service.py` |
| T11 | Media | **Código OCR muerto** (3 archivos) con imports de librerías no instaladas; `trocr_service.py` en realidad usa Tesseract. Además `ocr_service.py` usa `print` para depurar. | `patients/services/ocr*` |
| T12 | Baja | `/admin/` habilitado sin modelos registrados: superficie de ataque sin utilidad, o herramienta de soporte incompleta. | `admin.py` vacíos |
| T13 | Baja | Validación de imágenes solo por tamaño y atributo `accept`; Pillow valida que sea imagen, pero no se limita resolución ni se eliminan metadatos EXIF (geolocalización en fotos de celular) (inferido). | `forms/patient.py`, `forms/notes.py` |
| T14 | Baja | `Patient.age` y validaciones usan `date.today()` (hora del servidor) en vez de `timezone.localdate()`; en el contenedor (UTC) puede desfasar un día por la noche (inferido). | `models/patient.py`, `forms/*` |
| T15 | Baja | La búsqueda carga todos los nombres del psicólogo en Python (aceptable para cientos de pacientes; documentado en el código). | `views/patient.py` |
| T16 | Baja | Documentación duplicada: `design/DESIGN.md` y `static/img/DESIGN.md` difieren; la segunda se publicaría en `/static/` en desarrollo. `CLAUDE.md` vacío. `asgi.py` y comentarios plantilla de Django sin uso. | Árbol |
| T17 | Baja | `models/__init__.py` importa `models`, `HistoricalRecords` y `Psychologist` sin usarlos; `views/__init__.py` no reexporta `PasswordChangeView`. | Archivos citados |
| T18 | Baja | Sin CI ni linters; no se sabe si las pruebas pasan (no se ejecutaron). | Árbol |
| T19 | Baja | `HSTS` en 0 por defecto y sin `SECURE_SSL_REDIRECT`; la landing promete HTTPS, que depende del hosting. | `settings.py`, `landing.html` |

Puntos fuertes que conviene saber: aislamiento por dueño centralizado y con prueba que obliga a todas las vistas a usarlo; mensajes flash sin datos clínicos; logout solo por POST; correo normalizado; formularios accesibles y validados en servidor; borrado lógico de notas; `.env` fuera de git; imagen Docker sin root.

## 13. Recomendaciones para la versión mejorada

### Conservar (lógica de negocio valiosa)
- **Aislamiento por psicólogo** (`permissions.py` + `test_isolation.py`) como regla de arquitectura.
- **Alta progresiva** (4 datos obligatorios) y **completitud del expediente** como invitación, no bloqueo.
- **Notas no destructivas** (archivar/restaurar) + **auditoría** de cambios.
- **Escala Nunca / Pasado / Presente** y guardado parcial del historial.
- Familia por registros individuales (no listas paralelas), en transacción.
- Borrador local en `sessionStorage`, dictado con consentimiento, reglas de privacidad del DESIGN.md (sin nombres en títulos/URLs/avisos).
- Sistema de diseño (`design/DESIGN.md`, tokens CSS) y accesibilidad.
- Configuración por entorno, Docker y pruebas existentes.

### Prioridad Alta
1. **Servir media de forma privada**: vista autenticada que compruebe dueño (o almacenamiento tipo S3 privado con URLs firmadas). Corrige T1 y T2.
2. **Actualizar Django a 5.2 LTS** y revisar el resto de dependencias (T3).
3. **Rotar `SECRET_KEY` y credenciales de BD** expuestas en el historial; decidir si purgar historial (T4, T5).
4. **Baja/archivo de pacientes** y corrección de altas duplicadas (U1).
5. **Recuperación de contraseña** por correo (requiere servicio de email) (U2).
6. Decidir el **plan de migración de datos** desde la versión 2025 si hay datos reales (T6).

### Prioridad Media
7. **Exportar/imprimir** expediente y notas (PDF) (U3).
8. **Pantalla de historial de cambios** por paciente/nota (U4).
9. Limitar intentos de login, considerar 2FA y caducidad de sesión por inactividad (T9). Excluir `password` del historial (T8).
10. Decidir el destino de la **nube de palabras**: mostrarla en el expediente (y generarla en segundo plano) o eliminarla junto con nltk/wordcloud/matplotlib (U5, T10).
11. Historial médico **configurable** (preguntas por psicólogo o por tipo de paciente, opción "sin respuesta") (U6, U7).
12. Notas estructuradas opcionales (plantillas, campos como motivo/intervención/acuerdos) y truncado en la lista (U10, U12).
13. Permitir corregir la cédula (con validación) (U8). Quitar EXIF de las imágenes (T13).
14. CI con pruebas y linters (T18); usar `timezone.localdate()` (T14).

### Prioridad Baja
15. **Eliminar** el código OCR muerto (T11) — o, si el OCR es un objetivo de producto, rediseñarlo como servicio aparte (no cargar torch en el proceso web).
16. Eliminar `static/img/DESIGN.md`, imports sobrantes, `asgi.py` si no se usará, y desactivar `/admin/` o registrar modelos con permisos estrictos (T12, T16, T17).
17. Funciones nuevas a valorar: agenda/citas, motivo de consulta, diagnóstico, plan de tratamiento (U9).
18. HSTS y redirección HTTPS explícita (T19).

## 14. Preguntas abiertas

1. **¿Hay datos reales en producción?** ¿Existe una base de datos de la versión de 2025 (MySQL) o de esta (PostgreSQL) con pacientes reales que haya que migrar? (las migraciones se reiniciaron).
2. **¿Está desplegado hoy?** ¿En Render u otro hosting? ¿Con qué dominio? (para dimensionar T1).
3. **¿El repositorio es o fue público?** Determina si los secretos del historial (T4) requieren purga además de rotación.
4. **Usuarios**: ¿un psicólogo por cuenta, o se necesitan clínicas con varios psicólogos, secretarias o supervisores que compartan pacientes?
5. **Población**: ¿atienden mayormente niños/adolescentes? (las 9 preguntas lo sugieren). ¿Las preguntas deben ser configurables?
6. **OCR**: ¿digitalizar notas manuscritas sigue siendo objetivo del producto o se elimina?
7. **Nube de palabras**: ¿qué uso clínico esperaban darle? ¿Se muestra o se elimina?
8. **Requisitos legales**: ¿deben cumplir la NOM-004-SSA3-2012 (expediente clínico) y la LFPDPPP (datos personales)? Esto define conservación mínima, aviso de privacidad, consentimiento informado, firma y exportación.
9. **Borrado**: ¿qué debe pasar con el expediente al dar de baja a un paciente o cerrar una cuenta (conservar N años, anonimizar, exportar)?
10. **Correo**: ¿qué servicio de email pueden usar (para recuperar contraseña y avisos)?
11. **Dictado**: ¿es aceptable que el audio vaya a Google/Microsoft, o se requiere transcripción local/privada?
12. **Nombre del producto**: ¿"SigmundFiles" es definitivo? (la versión 2025 usaba "KleinNotes").
13. **Funciones nuevas**: ¿la versión mejorada debe incluir agenda/citas, cobros, diagnóstico (CIE/DSM) o reportes?
14. ¿Autorizas ejecutar la suite de pruebas localmente con SQLite temporal (`python manage.py test`) para confirmar el estado real? No escribe en la base de datos de producción.
