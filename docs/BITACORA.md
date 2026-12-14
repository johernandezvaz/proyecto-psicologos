# Bitácora de accesos al expediente

> Regla permanente (CLAUDE.md): **toda lectura de datos clínicos queda en la bitácora.**
> Modelo: `patients.models.AccessLog`. Migraciones: `patients/0007` (tabla y *triggers*) y `patients/0008` (acciones nuevas, nota y detalle).

## Qué se registra

| Acción (`action`) | Cuándo | Vista |
|---|---|---|
| `view` · Abrió el expediente | Cualquier pestaña del expediente (`/patients/<id>/`) | `PatientDetailView` |
| `edit_view` · Abrió un formulario de edición | `GET` de cada sección de edición (datos, historial, familia); la sección va en `detail` | `PatientUpdateView` |
| `note_view` · Leyó una nota | Editor de la nota (`detail = "Editor"`) y vista de lectura; guarda la nota en `note` | `NoteUpdateView`, `NoteDetailView` |
| `export` · Exportó el expediente a PDF | Cada exportación; `detail` dice qué opciones se eligieron | `PatientExportView` |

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
