# Checklist de seguridad: pasos manuales

> Fecha: 2026-12-12, actualizada el 2026-12-14 (fase «integridad del expediente», sección D4).
> Acompaña a la fase de seguridad, despliegue y limpieza (pasos 1–10).
> Ningún paso de esta lista se ejecutó de forma automática: todos tocan credenciales, servicios externos o el historial de git, y te corresponden a ti.
> Orden sugerido: **A → B → C** (rotar credenciales antes de desplegar y antes de decidir sobre el historial).

## A. Credenciales expuestas (T3, T7)

Los commits de 2025 (`266681e` … `b026d79`) contienen en `sigmundfiles/settings.py` una `SECRET_KEY` fija y el usuario y la contraseña de MySQL. Además, el `.env` local tiene las credenciales actuales de PostgreSQL y de Cloudinary. Todo eso se considera comprometido.

- [ ] **Cambiar `SECRET_KEY`.**
  - Genera una nueva: `python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"`.
  - Ponla en el panel de Render (Environment) y en tu `.env` local. Usa valores **distintos** en desarrollo y producción.
  - Efecto: se cierran todas las sesiones abiertas y caducan los enlaces firmados por Django. Es lo esperado.
- [ ] **Cambiar la contraseña de PostgreSQL** en el proveedor de la base y actualizar `DATABASE_URL` en Render y en tu `.env`.
  - Recomendado: un usuario de base distinto para desarrollo, o una base local (`sqlite:///db.sqlite3`), para que tu `.env` no tenga acceso a datos de producción.
- [ ] **Generar un API secret nuevo de Cloudinary** (Settings › API Keys › Generate new API key) y **revocar el anterior**.
  - Actualiza `CLOUDINARY_API_KEY` y `CLOUDINARY_API_SECRET` en Render y en `.env`.
- [ ] **Quitar `CLOUDINARY_UPLOAD_PRESET` de tu `.env`.** No se usa: las subidas van firmadas desde el servidor y el código la anula.
- [ ] **Eliminar la base MySQL de 2025** si ya no se usa.
  - Antes, decide si tiene datos reales de pacientes que haya que migrar o conservar (ver la pregunta abierta 1 de `docs/ANALISIS_SISTEMA.md`). Si los tiene, exporta un respaldo cifrado y después bórrala.
  - Si no puedes borrarla todavía, al menos cambia su contraseña: la del historial de git sigue siendo válida mientras no la cambies.

## B. Historial de git

- [ ] **Decidir si se purga el historial.**
  - Si el repositorio **es o fue público**, o lo clonaron terceros, cambiar las credenciales (sección A) es obligatorio, y purgar solo reduce la exposición futura.
  - Para purgar: `git filter-repo` (o BFG) sobre `sigmundfiles/settings.py` en esos commits, después `git push --force` y pedir a cada colaborador que vuelva a clonar. GitHub puede conservar vistas en caché de commits antiguos: abre un ticket de soporte si hace falta.
  - Si decides **no** purgar, documenta que esas credenciales están revocadas.
- [ ] **No confíes solo en gitleaks para esto.** El job de CI (gitleaks 8.30.1, reglas por defecto) **no detecta** la `SECRET_KEY` ni la contraseña de MySQL de esos commits, porque su formato no coincide con ninguna regla. Hoy da verde sobre todo el historial. La única excepción configurada (`.gitleaks.toml`) es la contraseña ficticia de `patients/tests/factories.py`.

## C. Cloudinary y privacidad (T6)

- [ ] **Revisar la región de almacenamiento** de tu cuenta de Cloudinary (por defecto, EE. UU.) y si tu plan permite elegirla.
- [ ] **Revisar el contrato**: términos de servicio y DPA (acuerdo de tratamiento de datos) de Cloudinary. Confirma que actúa como encargado y que no usa las imágenes para otros fines.
- [x] **Encargados en el aviso de privacidad**: `/privacidad/` ya lista Render, PostgreSQL, Cloudinary, el correo (Resend) y el dictado (Google o Microsoft). Faltan los datos marcados `[COMPLETAR]` (ver D4).

## D. Despliegue de esta fase

- [ ] **Render › Environment**: dar valor a `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY` y `CLOUDINARY_API_SECRET` (ahora están en `render.yaml` con `sync: false`). Sin ellas el servicio no arranca.
- [ ] **Quitar el disco persistente** del servicio en el panel de Render si ya estaba creado. El Blueprint ya no lo declara, pero Render no siempre borra recursos existentes al sincronizar.
- [ ] **Migraciones nuevas** (se aplican solas al arrancar si `RUN_MIGRATIONS=true`):
  - `accounts.0002_historial_sin_contrasena`: vacía los hashes de contraseña del historial y quita esas columnas.
  - `patients.0005_eliminar_nube_de_palabras`: elimina la tabla de nubes de palabras.
  - `axes`: tablas del límite de intentos de login.
- [ ] **Después de migrar, en PostgreSQL**: `VACUUM FULL accounts_historicalpsychologist;`. Sin esto, los hashes borrados pueden seguir en disco hasta que el autovacuum reutilice el espacio. Bloquea la tabla unos segundos: hazlo en un momento de poco uso.
- [x] ~~`delete_word_clouds`~~: ya se limpió Cloudinary y el comando se eliminó en la fase 4.
- [ ] **Huérfanos en Cloudinary**: `python manage.py cleanup_orphan_media` para listarlos (desde la fase 4 no lista lo que el historial de cambios siga citando). Revisa la lista y luego ejecuta `--delete`. Por defecto ignora los recursos de menos de 24 h. Conviene repetirlo de vez en cuando (por ejemplo, una vez al mes).
- [ ] **IP real detrás del proxy**: el límite de intentos usa `TRUSTED_PROXY_COUNT=1` (el proxy de Render). Tras desplegar, provoca un intento fallido y revisa en el log `AXES: ... login failure` que se haya registrado. Si pones Cloudflare u otro proxy delante, súbelo a 2.
- [ ] **HTTPS y HSTS**: con `DEBUG=False`, ahora todo HTTP se redirige a HTTPS y se envía HSTS de 1 año. Si vas a usar un dominio propio, confirma que su certificado funciona **antes** de apuntarlo: una vez enviado HSTS, los navegadores no aceptarán HTTP en ese dominio durante un año. Para desactivarlo temporalmente: `SECURE_HSTS_SECONDS=0`.
- [ ] **Health check de Render** (`/`): ahora responde 301 si la petición llega por HTTP sin `X-Forwarded-Proto`. Render acepta respuestas 3xx como sanas; confirma que el primer despliegue queda en *Live*.
- [ ] **Imágenes con la CSP**: verifica en producción que las fotos se ven. Las URLs firmadas usan `api.cloudinary.com` y la entrega `res.cloudinary.com`, y los dos están permitidos en `img-src`. No se pudo probar con una cuenta real de Cloudinary.
- [ ] **Plan de Render**: sin disco, el plan *free* bastaría técnicamente. Se dejó *starter* porque el free se duerme tras 15 min sin tráfico. Decide según el costo.

## D2. Despliegue de la fase 2 (cuenta y expediente)

- [ ] **Correo**: las seis variables `EMAIL_*` y `DEFAULT_FROM_EMAIL` ya están en `render.yaml` con `sync: false`. Si falta alguna, la app arranca igual, pero no envía correos (el log dice qué variable falta, nunca su valor). Comprueba el envío con `python manage.py send_test_email <tu correo>`, en local y en Render (Shell).
- [ ] **Correo por Resend** (el plan gratis de Render bloquea los puertos SMTP 25, 465 y 587; por eso Gmail fallaba con `Network is unreachable`). En el panel de Render:
  - `EMAIL_HOST=smtp.resend.com`, `EMAIL_PORT=2587`, `EMAIL_USE_TLS=True`, `EMAIL_HOST_USER=resend`;
  - `EMAIL_HOST_PASSWORD` = una API key creada en el panel de Resend con permiso **Sending access** limitado a `sigmundfiles.com` (se pega directo en Render, no en el repo ni en chats);
  - `DEFAULT_FROM_EMAIL=SigmundFiles <no-reply@sigmundfiles.com>`.
  - El dominio debe estar **Verified** en Resend (ver `docs/DOMINIO.md`). Los límites de 3 envíos por correo y 10 por IP cada hora siguen vigentes; el plan gratis de Resend permite 100 correos al día.
- [ ] **Migraciones nuevas** (se aplican solas con `RUN_MIGRATIONS=true`):
  - `accounts.0003` (límite de recuperación) y `accounts.0004` (códigos de recuperación de 2 pasos).
  - `otp_totp`: dispositivos TOTP de django-otp.
  - `patients.0006`: `archived_at` y `archive_reason` en pacientes.
  - `patients.0007`: bitácora de accesos con *triggers* de PostgreSQL que rechazan UPDATE, DELETE y TRUNCATE. Para corregir algo ahí habrá que quitar el trigger a mano: es intencional.
- [ ] **Imagen Docker**: ahora instala Pango/HarfBuzz para WeasyPrint (el PDF). La imagen pasó de ~308 MB a ~410 MB.
- [ ] **Verificación en dos pasos**: actívala en tu propia cuenta (Perfil). Guarda los 10 códigos de recuperación fuera del teléfono. Desde la fase 4 se puede hacer obligatoria con `REQUIRE_2FA` (ver D4).
- [ ] **Recuperación sin teléfono ni códigos**: no hay autoservicio (sería una puerta trasera). Hoy se resuelve borrando a mano los dispositivos del usuario (`TOTPDevice` y `RecoveryCode`) después de verificar su identidad por otro medio.
- [ ] **Log de accesos de Render**: Gunicorn usa `gunicorn.conf.py`, que sustituye por `[token]` el token de los enlaces de recuperación. Tras desplegar, abre un enlace de prueba y confirma en el log que el token no aparece.
- [x] **Bitácora de accesos**: ya tiene pantallas (pestaña «Accesos» y «Actividad de la cuenta»). La decisión es no purgar nada; ver `docs/BITACORA.md`.

## D3. Despliegue de la fase 3 (SEO y vista previa al compartir)

- [x] **`SITE_URL`**: ya fijada en `render.yaml` como `https://sigmundfiles.com`, junto con `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` (2026-12-14).
- [ ] **Health check**: `render.yaml` pasa de `/` a `/healthz` (200 sin base de datos ni redirecciones).
  - Si el servicio se creó como Blueprint, se aplica al sincronizar.
  - Si no, cámbialo a mano en Settings › Health Check Path.
- [ ] **Opcionales**: `GOOGLE_SITE_VERIFICATION` y `BING_SITE_VERIFICATION` (solo el valor de `content`). `CANONICAL_HOST_REDIRECT` queda en `False` hasta tener dominio propio.
- [x] **Dominio `sigmundfiles.com`**: verificado en Render y `CANONICAL_HOST_REDIRECT=True` en `render.yaml` (2026-12-14).
- [ ] **Variables en el panel de Render**: si el servicio no es Blueprint, `render.yaml` no se aplica. Pon a mano `SITE_URL=https://sigmundfiles.com` y `CANONICAL_HOST_REDIRECT=True`, y revisa `REQUIRE_2FA` y `CLOUDINARY_FOLDER` (`docs/DOMINIO.md`).
- [ ] **Buscadores y comprobaciones tras desplegar**: pasos 2 a 4 de `docs/DOMINIO.md` (redirecciones, Search Console y Bing).
- [ ] **Privacidad**: robots.txt solo deja rastrear la landing, el login y el registro. Todo lo demás (sesión, recuperación con token, 2FA, errores) responde con `X-Robots-Tag: noindex, nofollow` y la meta `noindex`. Hay una prueba que recorre todas las rutas privadas.

## D4. Despliegue de la fase 4 (integridad del expediente)

- [ ] **Migraciones nuevas** (se aplican solas con `RUN_MIGRATIONS=true`):
  - `patients.0008_bitacora_completa`: acciones nuevas, nota y detalle en la bitácora.
  - `patients.0009_proteger_expedientes`: `Patient.psychologist` pasa a `on_delete=PROTECT`. Borrar una cuenta con pacientes falla a propósito.
  - `accounts.0005_verificacion_de_correo`: `email_verified_at` y el límite de reenvíos. **Marca como verificadas todas las cuentas existentes** (con su fecha de alta); no activa ninguna inactiva.
  - `accounts.0006_aceptacion_aviso_privacidad`: tabla `LegalAcceptance`.
  - `accounts.0007_consentimiento_dictado`: `dictation_consent_at` en la cuenta.
- [ ] **Cuentas existentes y el aviso de privacidad**: ninguna tiene aceptación guardada, así que todas verán la pantalla «Acepta el aviso de privacidad» al entrar. Es lo esperado.
- [ ] **Dictado**: el consentimiento ahora vive en la cuenta. A quien ya lo había dado en su navegador se le volverá a pedir una vez.
- [ ] **Registro con verificación de correo**: las cuentas nuevas quedan inactivas hasta abrir el enlace (24 h, un solo uso). **Requiere que el correo funcione en Render** (D2): sin SMTP, nadie podrá activar su cuenta. Prueba un registro completo después de desplegar.
- [ ] **Token del enlace de verificación en el log**: `sigmundfiles/log_redaction.py` ahora también tapa `/accounts/verify/<uid>/<token>/`. Tras desplegar, abre un enlace de prueba y confirma en el log de Render que el token no aparece.
- [ ] **`REQUIRE_2FA`** (nueva, por defecto `False`). Está en `render.yaml` con `value: "False"`, así que para activarla **cambia el archivo** (un cambio solo en el panel se pierde al sincronizar el Blueprint). Antes de activarla, activa tú la 2FA en tu cuenta.
- [ ] **Aviso de privacidad y términos** (`/privacidad/`, `/terminos/`): se publicaron sin banner ni marcadores para la beta, así que **les faltan datos que no se ven a simple vista**. La lista exacta está en `docs/MISSING_COMPLIANCE.md`. Antes de abrir el registro al público, complétala y que un abogado revise ambas páginas. Al publicar la versión revisada, cambia `LEGAL_VERSION` en `accounts/legal.py`: todos volverán a aceptar al entrar.
- [ ] **PDF con imágenes**: se lee cada imagen desde Cloudinary en el servidor. Pruébalo en producción con un expediente con fotos: aquí no se pudo probar con Cloudinary real ni con Pango (Windows).
- [ ] **Imágenes que ya no se borran**: las reemplazadas siguen en Cloudinary mientras el historial las cite. El espacio usado crecerá con el tiempo; vigílalo en el panel de Cloudinary.

## E. Recomendado (opcional)

- [ ] Proteger la rama `main` en GitHub exigiendo que pasen los 4 jobs de CI (Pruebas, Ruff, pip-audit, gitleaks).
- [ ] `ADMIN_ENABLED` sigue en `False`. Si algún día lo activas, crea antes un superusuario con contraseña fuerte y registra los modelos con permisos de solo lectura.
