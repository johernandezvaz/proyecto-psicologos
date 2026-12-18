# FreudNote — contexto del proyecto

> Antes se llamaba SigmundFiles. Los nombres internos se quedan: paquete `sigmundfiles/`, carpeta de Cloudinary y `sigmundfiles.onrender.com`.

Expediente clínico web (Django 5.2) para psicólogos en consulta privada en México.
Análisis completo del sistema: `docs/ANALISIS_SISTEMA.md`. Sistema de diseño: `design/DESIGN.md`. Pasos manuales: `docs/SECURITY_CHECKLIST.md`. Datos legales que faltan: `docs/MISSING_COMPLIANCE.md`.

## Hechos del negocio (confirmados por el responsable, 2026-12-14)

- El repositorio **nunca ha sido público**.
- En producción (Render) **solo hay datos de prueba**. No hay datos de 2025 que migrar.
- **Una cuenta = un psicólogo independiente.** No hay clínicas, roles ni pacientes compartidos todavía.
- **Dominio**: `freudnote.com` (canónico, sin www, igual que en Render). `www.freudnote.com` lo redirige Render; `sigmundfiles.onrender.com`, la app (`docs/DOMINIO.md`).

## Normativa

- El expediente se conserva **un mínimo de 5 años desde el último acto** (NOM-004-SSA3-2012).
- Las **imágenes de notas** y las **notas archivadas** forman parte del expediente: se conservan y se exportan.
- Datos personales sensibles (LFPDPPP): aviso de privacidad, encargados y transferencias declarados.

## Reglas permanentes

1. **Aislamiento por psicólogo**: cada quien ve solo lo suyo; lo ajeno responde **404** (`patients/permissions.py`, `PsychologistScopedMixin`).
2. **Nada clínico se borra**: se archiva (`archived_at`). Tampoco se borran archivos que el historial siga referenciando.
3. **Toda lectura de datos clínicos queda en la bitácora** (`AccessLog`).
4. **Sin datos clínicos** en `<title>`, URLs, correos, mensajes flash ni logs.
5. **CSP estricta**: sin JS ni CSS en línea (nada de `style=""`, `onclick`, `<script>` sin `src`).
6. Textos de la interfaz en **español de México**.
7. Seguir **`design/DESIGN.md`** (tokens de `static/css/tokens.css`, un CTA primario por pantalla, accesibilidad).
8. **Pruebas en SQLite y sin red** (sin Cloudinary, SMTP ni servicios externos).

## Comandos

- Pruebas: `python manage.py test` (los settings detectan el modo prueba; no hace falta `.env`).
- Migraciones al día: `python manage.py makemigrations --check --dry-run` (con `SECRET_KEY`, `DATABASE_URL=sqlite:///:memory:` y `DEBUG=True`).
- Lint: `ruff check .`
- En Windows sin Pango, la prueba que genera el PDF real se omite; en CI sí corre.
