# Bitácora de accesos al expediente

> Regla permanente (CLAUDE.md): **toda lectura de datos clínicos queda en la bitácora.**
> Modelo: `patients.models.AccessLog`. Migraciones: `patients/0007` (tabla y *triggers*) `patients/0008` (acciones nuevas, nota y detalle) y `patients/0010` (`action` admite hasta 20 caracteres, para `analysis_view`).

## Qué se registra

| Acción (`action`) | Cuándo | Vista |
|---|---|---|
| `view` · Abrió el expediente | Cualquier pestaña del expediente (`/patients/<id>/`) salvo «Análisis»; también una foto anterior desde «Cambios» (`detail = "Foto del historial de cambios"`) | `PatientDetailView`, `PatientHistoryImageView` |
| `edit_view` · Abrió un formulario de edición | `GET` de cada sección de edición (datos, historial, familia); la sección va en `detail` | `PatientUpdateView` |
| `note_view` · Leyó una nota | Editor de la nota (`detail = "Editor"`), vista de lectura y una imagen anterior de la nota desde «Cambios» (`detail = "Imagen del historial de cambios"`); guarda la nota en `note` | `NoteUpdateView`, `NoteDetailView`, `PatientHistoryImageView` |
| `analysis_view` · Abrió el análisis de patrones | Pestaña «Análisis» (`?seccion=analisis`), con cualquier rango o vista. `detail` va vacío: los términos y fragmentos son clínicos | `PatientDetailView` |
| `export` · Exportó el expediente a PDF | Cada exportación; `detail` dice qué opciones se eligieron (p. ej. «PDF con notas archivadas, sin imágenes») | `PatientExportView` |

Cada fila guarda: usuario, paciente, nota (si aplica), acción, detalle sin datos clínicos, IP real (detrás del proxy, `TRUSTED_PROXY_COUNT`) y fecha.

- Solo se registra **después** de comprobar que el expediente es del psicólogo en sesión: un acceso ajeno responde 404 y no deja fila.
- **Sin ruido**: una lectura igual (mismo usuario, paciente, acción, nota y detalle) en menos de **5 minutos** no se repite. Las **exportaciones se registran siempre**, porque cada una saca una copia del sistema.
- No se registran las páginas que no muestran datos clínicos: lista de pacientes, dashboard, alta de paciente, formulario de nota nueva, confirmaciones de baja.

## Dónde se consulta

- **Expediente › pestaña «Accesos»**: todos los accesos a ese paciente, paginados (fecha, acción, IP).
- **Perfil › Actividad de la cuenta** (`/accounts/profile/activity/`):
  - inicios de sesión exitosos (`axes.AccessLog`) y fallidos (`axes.AccessFailureLog`, activado con `AXES_ENABLE_ACCESS_FAILURE_LOG`), buscados por el correo actual de la cuenta;
  - los últimos 20 accesos de la cuenta a expedientes.
- Cada psicólogo ve solo lo suyo (aislamiento por psicólogo; lo ajeno responde 404).

## Conservación

- **No hay borrado ni retención automática.** La tabla es *append-only*: modificar o borrar lanza `PermissionDenied` y, en PostgreSQL, un *trigger* rechaza `UPDATE`, `DELETE` y `TRUNCATE`.
- Se conserva al menos lo mismo que el expediente: **5 años desde el último acto** (NOM-004). Hoy no se purga nunca.
- Si algún día se define una purga, tendrá que quitarse el *trigger* a mano en una migración explícita y documentarse aquí.
- Los intentos fallidos de axes tienen su propio límite: se guardan como máximo `AXES_ACCESS_FAILURE_LOG_PER_USER_LIMIT` (1000) por correo.
- Si el psicólogo cambia de correo, sus inicios de sesión anteriores ya no aparecen en «Actividad de la cuenta» (siguen en la base).

## Archivos que el historial sigue citando

Relacionado con la regla «nada clínico se borra»: una foto o imagen de nota reemplazada o quitada **no se borra** de Cloudinary mientras alguna fila de las tablas `Historical*` la cite (`patients/media.py › is_referenced`). `cleanup_orphan_media` también revisa el historial antes de listar un recurso como huérfano.

## Análisis de patrones

- Se calcula en el servidor, al momento y solo para el psicólogo dueño (404 para lo ajeno). No genera imágenes ni archivos y nada sale a Cloudinary ni a otro servicio.
- Los conteos por nota (`NoteTerm`) son un dato derivado del contenido: se recalculan al crear o editar una nota y no llevan historial propio (el historial está en la nota).
- Los términos y fragmentos no van en `<title>`, en la URL, en mensajes flash, en logs ni en correos. «Ignorar este término» manda el término por `POST` y redirige sin él.
