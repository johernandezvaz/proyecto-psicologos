# Datos de cumplimiento que faltan

> Fecha: 2026-12-14. Páginas: `templates/legal/privacy.html` (`/privacidad/`) y `templates/legal/terms.html` (`/terminos/`).
> Versión publicada: `LEGAL_VERSION` en `accounts/legal.py` (hoy `2026-12-14`).

Las dos páginas se dejaron **sin marcadores visibles** para que los psicólogos que prueban la versión beta no vean un texto a medias. Por eso, en vez de `[COMPLETAR]`, lo que faltaba **se quitó del texto** (o se dejó en términos generales). Esta lista dice exactamente qué falta, dónde va y cómo quedó hoy.

Nada de esto se inventó: lo que está publicado sale del código o de lo confirmado por el responsable del proyecto.

## Cómo usar esta lista

1. Reúne el dato (columna «Qué falta»).
2. Agrégalo en la página y sección indicadas.
3. Antes de abrir el registro al público, un abogado revisa ambas páginas completas.
4. Al publicar el texto revisado, **sube `LEGAL_VERSION`** en `accounts/legal.py`: todas las cuentas tendrán que aceptarlo de nuevo al entrar (`LegalAcceptanceMiddleware`).
5. Marca aquí cada punto resuelto.

Prioridad: **Alta** = exigido por la LFPDPPP para un aviso de privacidad válido. **Media** = necesario antes de cobrar o abrir al público. **Baja** = recomendable.

## Aviso de privacidad (`/privacidad/`)

| # | Prioridad | Sección | Qué falta | Cómo quedó hoy |
|---|---|---|---|---|
| P1 | Alta | 1. Quién es responsable | **Identidad del responsable**: nombre o razón social, domicilio y RFC. | «SigmundFiles es responsable del tratamiento…», sin persona física ni moral identificada. |
| P2 | Alta | 1. Quién es responsable | **Confirmar con asesoría legal el reparto de papeles**: el psicólogo(a) como responsable de los datos de sus pacientes y SigmundFiles como encargado. | El texto ya afirma ese reparto; falta validarlo. |
| P3 | Alta | 7. Derechos ARCO | **Medio para ejercer los derechos ARCO**: correo (u otro medio) de contacto de privacidad. | Solo dice qué se puede hacer desde el perfil y la exportación a PDF. No hay medio de contacto. |
| P4 | Alta | 7. Derechos ARCO | **Requisitos de la solicitud ARCO** (qué debe incluir: nombre, identificación, derecho que ejerce, etc.). | Se quitó. |
| P5 | Alta | 7. Derechos ARCO | **Plazo de respuesta** a las solicitudes ARCO. | Se quitó. |
| P6 | Alta | Sección nueva «Contacto» | **Contacto general**: correo, teléfono y domicilio. | La sección se eliminó. Al tenerlo, agrégala como 9. |
| P7 | Alta | 4. Encargados y transferencias | **Proveedor de PostgreSQL**: nombre de la empresa. Está en la `DATABASE_URL` de Render (solo el nombre del proveedor; nunca copies la URL). | La fila dice «Proveedor de base de datos PostgreSQL». |
| P8 | Alta | 4. Encargados y transferencias | **País o región de cada proveedor**: PostgreSQL, Cloudinary (región de la cuenta; por defecto EE. UU.), correo (Gmail) y dictado (Google o Microsoft). | Se quitó la columna «Dónde». Solo se publica la región de Render (Oregón, EE. UU.), que sale de `render.yaml`. Al tener los datos, recupera la columna. |
| P9 | Media | 4. Encargados y transferencias | **Contratos o DPA** (acuerdos de tratamiento de datos) con Render, el proveedor de PostgreSQL, Cloudinary y el de correo. Confirmar que ninguno usa los datos para otros fines. | Se quitó. |
| P10 | Media | 4. Encargados y transferencias | **Si las transferencias internacionales necesitan consentimiento expreso** o están exceptuadas (art. 37 LFPDPPP). | El texto dice que hay transferencias, sin base legal. |
| P11 | Media | 5. Cuánto tiempo los conservamos | **Qué pasa con los datos al cerrar una cuenta**. Ojo: el sistema no permite borrar una cuenta con pacientes (`on_delete=PROTECT`) y el expediente se conserva 5 años desde el último acto. | Se quitó. Hoy no existe una función para cerrar la cuenta. |
| P12 | Baja | 4. Encargados y transferencias | **Proveedor de correo definitivo**: Gmail es temporal. Al cambiarlo, actualiza la fila. | Dice «hoy, Gmail de Google». |

## Términos de uso (`/terminos/`)

| # | Prioridad | Sección | Qué falta | Cómo quedó hoy |
|---|---|---|---|---|
| T1 | Alta | 1. El servicio | **Quién presta el servicio**: nombre o razón social (el mismo dato que P1). | Se quitó «Lo presta…». |
| T2 | Media | 2. Tu cuenta | **Validación de la cédula profesional**: si se verificará y qué pasa si es falsa. | Se quitó. Hoy solo se pide y debe ser única. |
| T3 | Media | Sección nueva «Disponibilidad y respaldos» | **Nivel de servicio**, mantenimientos, **respaldos** de la base de datos y su frecuencia. | La sección se eliminó. |
| T4 | Media | Sección nueva «Precio y pago» | **Costo**, forma de pago y cómo se cancela. Si la beta es gratuita, decirlo y hasta cuándo. | La sección se eliminó. |
| T5 | Media | Sección nueva «Fin del servicio y cierre de cuenta» | **Cómo se cierra una cuenta** y qué pasa con los expedientes (mismo tema que P11). | La sección se eliminó. |
| T6 | Media | Sección nueva «Responsabilidad» | **Límites de responsabilidad**. | La sección se eliminó. |
| T7 | Media | Sección nueva «Ley aplicable y contacto» | **Legislación y tribunales aplicables**, y contacto (mismo dato que P6). | La sección se eliminó. |

Hoy los términos tienen las secciones 1 a 5 (servicio, cuenta, expedientes, uso aceptable y cambios). Agrega las nuevas antes de «Cambios a estos términos» y vuelve a numerar.

## Otros pendientes de cumplimiento

- **Revisión legal completa** de ambas páginas. Ya no hay banner de borrador, pero el texto no lo ha revisado un abogado.
- **Aviso de privacidad del psicólogo a sus pacientes**: los términos dicen que cada psicólogo(a) es responsable de dar su propio aviso a sus pacientes y de obtener su consentimiento. SigmundFiles no ofrece hoy una plantilla; decidir si se ofrecerá.
- **Cloudinary**: confirmar la región de la cuenta y si el plan permite elegirla (mismo dato que P8; ver también `docs/SECURITY_CHECKLIST.md`, sección C).
