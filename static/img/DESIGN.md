# DESIGN.md — SigmundFiles

> Sistema de diseño de SigmundFiles, el expediente clínico para psicólogos.
> Estructura inspirada en un DESIGN.md editorial, adaptada a la marca y a una app que maneja datos clínicos.
> Regla de oro: **calma, legibilidad y confidencialidad** por encima de cualquier efecto visual.

## Overview

SigmundFiles se ve como un **cuaderno clínico de la Viena de 1900 hecho software**: papel cálido, tinta azul marino y un solo acento turquesa. La interfaz tiene que transmitir lo mismo que un buen consultorio: orden, silencio y confianza.

- El lienzo es un off-white cálido tipo papel (`{colors.canvas}` #F7F6F3) con tinta azul marino profunda (`{colors.ink}` #0F1D33).
- El color de marca es el **azul marino** `{colors.primary}` (#1A3560): CTAs, navegación activa y el logo.
- El **turquesa** `{colors.accent}` (#2AACC4) es el acento del logo y de pequeños detalles gráficos. **Nunca** se usa como color de texto ni de botón (no pasa contraste).
- La tipografía combina **Newsreader** (serif editorial, peso 300/400) para títulos con **Inter** para todo lo demás.
- En las pantallas clínicas no hay decoración. Las "nieblas" de color (`{colors.mist-*}`) solo existen en la landing.

**Características clave:**
- Lienzo papel cálido, tinta azul marino, un solo acento turquesa.
- Un solo CTA primario por pantalla: píldora azul marino.
- Títulos en Newsreader Light 300, nunca en negrita: voz serena y editorial.
- Cuerpo en Inter 400 con +0.15px de tracking.
- Tarjetas blancas con hairline de 1px; casi sin sombras.
- Ritmo de 96px entre secciones en la landing y de 32px dentro de la app.
- **La privacidad es parte del diseño**: nada de datos del paciente en títulos de pestaña, URLs ni notificaciones.

## Marca y logo

### Archivos

| Archivo | Uso |
|---|---|
| `logo.svg` | Logo principal (hoja + diván). Sobre fondos claros. |
| `logo-on-dark.svg` | Trazo blanco y acento turquesa. Sobre `{colors.primary}` o fondos oscuros. |
| `logo-mono.svg` | Una sola tinta (azul marino). Impresión, sellos, PDF en blanco y negro. |
| `favicon.svg` | Versión simplificada con trazo grueso y 2 renglones. Solo para tamaños ≤ 48px. |
| `favicon.ico`, `favicon-32.png` | Navegadores que no soportan favicon SVG. |
| `apple-touch-icon.png` (180), `icon-192.png`, `logo-512.png` | Íconos de inicio en móvil y web manifest. |

### Reglas

- **Tamaño mínimo:** 24px de alto para `logo.svg`. Por debajo de 48px usa `favicon.svg`.
- **Espacio libre:** alrededor del símbolo, como mínimo ¼ de su alto.
- **Wordmark:** "SigmundFiles" en Newsreader 400, `{colors.ink}`, tracking -0.01em, a la derecha del símbolo. El alto del texto es ≈ 45% del alto del símbolo y se alinea a su centro. Escríbelo en HTML con la fuente; no lo conviertas en imagen.
- El logo es un `<img>` con `alt="SigmundFiles"`; si va junto al wordmark, `alt=""` para no repetirlo.
- **No:** rotar, deformar, cambiar colores fuera de las 3 variantes, añadir sombras o degradados, ni colocarlo sobre fotos o sobre `{colors.accent}`.

## Colors

### Brand & Accent
- **Primary** (`{colors.primary}` — #1A3560): azul marino de marca. CTA primario, navegación activa, enlaces, logo. 12.2:1 sobre blanco.
- **Primary Active** (`{colors.primary-active}` — #12264A): hover y press del CTA.
- **Primary Soft** (`{colors.primary-soft}` — #E8ECF3): fondo de elementos seleccionados, fila activa del sidebar, badge informativo.
- **Accent** (`{colors.accent}` — #2AACC4): turquesa del logo. Solo para ilustraciones, iconos decorativos, el indicador de la pestaña activa y la barra de progreso. **Nunca en texto ni en fondos de botón** (2.7:1 sobre blanco).
- **Accent Ink** (`{colors.accent-ink}` — #13697A): turquesa oscuro, la única versión permitida en texto o iconos con significado (6.3:1).
- **Accent Soft** (`{colors.accent-soft}` — #E3F4F7): fondo suave para resaltar (p. ej. la nota recién guardada).

### Surface
- **Canvas** (`{colors.canvas}` — #F7F6F3): fondo de página, papel cálido.
- **Canvas Soft** (`{colors.canvas-soft}` — #FBFAF8): bandas alternas.
- **Surface Card** (`{colors.surface-card}` — #FFFFFF): tarjetas, formularios, editor de notas.
- **Surface Strong** (`{colors.surface-strong}` — #EFEDE8): badges neutros, avatar con iniciales, filas de encabezado de tabla.
- **Surface Dark** (`{colors.surface-dark}` — #1A3560): banda CTA de la landing, tarjeta de plan destacado.

### Hairlines
- **Hairline** (`{colors.hairline}` — #E6E3DD): divisor de 1px por defecto.
- **Hairline Soft** (`{colors.hairline-soft}` — #EFEDE8): divisores dentro de tarjetas.
- **Hairline Strong** (`{colors.hairline-strong}` — #D3CFC7): borde de inputs y paneles.

### Text
- **Ink** (`{colors.ink}` — #0F1D33): títulos y texto principal.
- **Body** (`{colors.body}` — #44505F): texto corrido.
- **Muted** (`{colors.muted}` — #5F6874): subtítulos, metadatos, fechas (5.2:1 sobre canvas).
- **Muted Soft** (`{colors.muted-soft}` — #8A929C): solo texto deshabilitado y placeholders. Nunca información necesaria.
- **On Primary** (`{colors.on-primary}` — #FFFFFF): texto sobre azul marino.

### Atmospheric (solo landing)
- **Mist Teal** (`{colors.mist-teal}` — #CFEFF4)
- **Mist Navy** (`{colors.mist-navy}` — #D9E1EE)
- **Mist Paper** (`{colors.mist-paper}` — #F1E9DC)

Son orbes radiales muy suaves detrás del hero de la landing. **Prohibidos dentro de la app**: en pantallas clínicas el fondo es siempre `{colors.canvas}` o `{colors.surface-card}`.

### Semantic

| Token | Texto / icono | Fondo | Uso |
|---|---|---|---|
| `{colors.success}` | #1A7046 | #E8F5EE | Guardado, confirmaciones |
| `{colors.warning}` | #9A5B00 | #FFF4E0 | Sesión por expirar, datos incompletos |
| `{colors.error}` | #B42318 | #FDECEC | Errores de validación y de sistema |
| `{colors.info}` | #1A3560 | #E8ECF3 | Avisos neutros |

Todos los pares texto/fondo cumplen WCAG AA (≥ 4.5:1). El estado nunca se comunica solo con color: siempre va con icono y texto.

### Escala del historial médico (Nunca / Pasado / Presente)

| Valor | Etiqueta | Estilo |
|---|---|---|
| `N` | Nunca | Neutro: `{colors.surface-strong}` + `{colors.body}` |
| `P` | Pasado | `{colors.warning}` suave + icono de reloj |
| `A` | Presente | `{colors.accent-soft}` + texto `{colors.accent-ink}` + punto sólido |

Sin rojo: un antecedente médico no es un error.

## Typography

### Font Family
- **Newsreader** (Google Fonts, OFL), pesos 300 y 400: títulos y wordmark. Fallback: `Georgia, 'Times New Roman', serif`.
- **Inter** (OFL), pesos 400, 500 y 600: cuerpo, UI, formularios, botones. Fallback: `system-ui, sans-serif`.
- **Ambas se sirven desde el propio servidor** (`static/fonts/*.woff2`). Prohibido usar Google Fonts u otro CDN: filtran la IP de los usuarios a terceros y rompen la CSP.

### Hierarchy

| Token | Size | Weight | Line Height | Letter Spacing | Use |
|---|---|---|---|---|---|
| `{typography.display-xl}` | 56px | 300 | 1.06 | -1.4px | Hero de la landing (Newsreader) |
| `{typography.display-lg}` | 40px | 300 | 1.12 | -0.6px | Encabezados de sección en la landing |
| `{typography.display-md}` | 30px | 300 | 1.2 | -0.3px | Título de página en la app ("Pacientes") |
| `{typography.display-sm}` | 24px | 400 | 1.25 | 0 | Nombre del paciente en el expediente |
| `{typography.title-md}` | 18px | 600 | 1.4 | 0 | Títulos de tarjeta y de sección (Inter) |
| `{typography.title-sm}` | 16px | 600 | 1.45 | 0.1px | Etiquetas de grupo, encabezados de tabla |
| `{typography.body-md}` | 16px | 400 | 1.6 | 0.15px | Texto por defecto |
| `{typography.body-note}` | 17px | 400 | 1.7 | 0.1px | Contenido de notas de sesión (lectura larga) |
| `{typography.body-sm}` | 14px | 400 | 1.5 | 0.1px | Metadatos, ayudas de campo |
| `{typography.caption-upper}` | 12px | 600 | 1.4 | 0.8px | Etiquetas en mayúsculas y badges |
| `{typography.button}` | 15px | 500 | 1.0 | 0 | Botones |
| `{typography.label}` | 14px | 500 | 1.4 | 0 | Labels de formulario |

### Principles
- Los títulos en Newsreader van en 300; solo el nombre del paciente usa 400 para destacar. **Nunca en negrita.**
- Inter nunca baja de 400 ni de 14px en información clínica.
- Las notas de sesión usan `{typography.body-note}` con un ancho máximo de 72ch: se leen como un documento, no como un chat.
- Números de expediente, fechas y edades llevan `font-variant-numeric: tabular-nums`.

## Layout

### Spacing System
- **Base:** 4px.
- **Tokens:** `{spacing.xxs}` 4 · `{spacing.xs}` 8 · `{spacing.sm}` 12 · `{spacing.base}` 16 · `{spacing.md}` 20 · `{spacing.lg}` 24 · `{spacing.xl}` 32 · `{spacing.xxl}` 48 · `{spacing.section}` 96.
- **Landing:** 96px entre bandas.
- **App:** 32px de padding de página y 24px entre tarjetas.

### Grid & Container
- Landing: máximo 1200px, 12 columnas.
- App: sidebar fijo de 248px más un área de contenido de hasta 1120px.
- Formularios: una columna de hasta 640px. Campos cortos (fecha, género, estado civil) en 2 columnas a partir de 768px.
- Expediente: encabezado de paciente + pestañas + contenido; columna lateral opcional de 320px (resumen) a partir de 1280px.

### Whitespace Philosophy
Mucho aire, pocas cosas por pantalla. Un psicólogo usa la app entre sesiones, con prisa: cada pantalla responde una sola pregunta ("¿quién es?", "¿qué pasó la última vez?", "escribe la nota").

## Elevation & Depth

| Nivel | Tratamiento | Uso |
|---|---|---|
| Flat | `{colors.canvas}` | Fondo de página |
| Card | `{colors.surface-card}` + 1px `{colors.hairline}` | Tarjetas, formularios |
| Hover | `0 4px 16px rgba(15, 29, 51, 0.06)` | Tarjetas clicables al hover (única sombra) |
| Overlay | `0 12px 32px rgba(15, 29, 51, 0.16)` + scrim `rgba(15, 29, 51, 0.4)` | Modales y diálogos |

## Shapes

| Token | Valor | Uso |
|---|---|---|
| `{rounded.xs}` | 4px | Tags inline |
| `{rounded.md}` | 8px | Inputs, selects, textarea |
| `{rounded.lg}` | 12px | Tarjetas compactas, items de lista |
| `{rounded.xl}` | 16px | Tarjetas principales, editor de notas, modales |
| `{rounded.pill}` | 9999px | Botones, badges, segmented control |
| `{rounded.full}` | 9999px | Avatares |

Los iconos son de línea, con trazo de 1.75px y terminaciones redondeadas, coherentes con el logo (p. ej. Lucide). Se sirven como SVG local, nunca desde un CDN.

## Components

### Navegación

**`top-nav` (landing)**: fondo `{colors.canvas}`, 64px de alto. Logo y wordmark a la izquierda; enlaces "Funciones · Seguridad · Precios"; a la derecha, "Iniciar sesión" (`button-outline`) y "Crear cuenta" (`button-primary`).

**`sidebar` (app)**: fondo `{colors.surface-card}`, 1px `{colors.hairline}` a la derecha, 248px.
- Arriba, el logo con wordmark.
- Ítems: Inicio, Pacientes, Notas, Perfil. Abajo: Cerrar sesión, como formulario POST.
- Ítem activo: fondo `{colors.primary-soft}`, texto `{colors.primary}` y barra de 3px `{colors.accent}` a la izquierda.
- El estado activo se calcula por **sección** (namespace de URL), no por coincidencia de texto.
- En móvil (< 768px) se convierte en drawer con botón hamburguesa y `aria-expanded`.

**`breadcrumbs`**: "Pacientes / Expediente / Notas". 14px, `{colors.muted}`; el nivel actual en `{colors.ink}`. Obligatorio en todas las pantallas a partir del segundo nivel.

### Buttons
- **`button-primary`**: fondo `{colors.primary}`, texto `{colors.on-primary}`, 15px/500, padding 10×20, 40px de alto, `{rounded.pill}`. Hover y press: `{colors.primary-active}`. **Uno por pantalla.**
- **`button-outline`**: transparente, 1px `{colors.hairline-strong}`, texto `{colors.ink}`.
- **`button-text`**: enlace con texto `{colors.primary}` y subrayado al hover.
- **`button-danger`**: outline con texto y borde `{colors.error}`. Siempre abre un diálogo de confirmación; nunca borra directamente.
- **Focus visible** en todos: anillo de 2px `{colors.primary}` con 2px de offset (`:focus-visible`).
- **Loading**: spinner y texto "Guardando…", botón deshabilitado para evitar doble envío.

### Forms
- **`text-input`**: `{colors.surface-card}`, 1px `{colors.hairline-strong}`, `{rounded.md}`, 44px de alto, padding 12×16. En foco, borde de 2px `{colors.primary}`.
- **`field`**: label arriba (`{typography.label}`), input, y texto de ayuda debajo (`{typography.body-sm}`, `{colors.muted}`).
  - Obligatorio: "*" con `aria-hidden` y "(obligatorio)" para lectores de pantalla.
  - Opcional: "(opcional)" en `{colors.muted}`.
- **`field-error`**: borde de 2px `{colors.error}`, icono y mensaje debajo en `{colors.error}`, conectado con `aria-describedby`. Al enviar con errores, un **resumen de errores** arriba del formulario enlaza a cada campo y recibe el foco. **Ningún error puede quedar invisible.**
- **`segmented-nunca-pasado-presente`**: tres opciones en píldora (Nunca / Pasado / Presente) con los estilos de la escala médica. Accesible como `radiogroup`. Va en una fila por pregunta: el texto de la pregunta a la izquierda y el control a la derecha; en móvil, el control baja debajo de la pregunta.
- **`photo-field`**: círculo de 96px con las iniciales o la foto, y botones "Subir foto" y "Quitar". Muestra la vista previa local antes de subir.

### Paciente y expediente
- **`patient-card`** (lista): `{colors.surface-card}`, `{rounded.lg}`, padding 16. Avatar de 40px, nombre en `{typography.title-md}`, edad y fecha de la última nota en `{colors.muted}`. Clic en toda la tarjeta. **No muestra teléfono, email ni dirección** en la lista.
- **`patient-header`** (expediente):
  - Avatar de 64px, nombre en `{typography.display-sm}`, y edad · género · "Paciente desde {fecha}".
  - Acciones a la derecha: "Nueva nota" (primario) y "Editar datos" (outline).
- **`record-tabs`**: Resumen · Datos personales · Historial médico · Familia · Notas. Pestaña activa con subrayado de 2px `{colors.accent}` y texto `{colors.ink}`. Cada pestaña tiene su URL, para compartir y para el botón "atrás".
- **`completeness-meter`**: barra delgada `{colors.accent}` sobre `{colors.surface-strong}`, con el texto "Expediente 60% completo · Falta: historial médico". Invita a completar el expediente, nunca bloquea.
- **`family-member-row`**: tarjeta compacta por familiar (nombre, parentesco, edad) con "Editar" y "Quitar". Se agrega uno por uno con "Agregar familiar" y un tipo (Padre/Madre/Tutor, Hermano/a, Vive en el hogar). Nunca se reemplazan todos de golpe.

### Notas de sesión
- **`note-editor`**:
  - Tarjeta `{rounded.xl}`. Arriba: fecha de sesión (editable) y duración.
  - Textarea amplio con `{typography.body-note}` y autoguardado de borrador, que muestra el estado "Borrador guardado · 10:42".
  - Adjuntos visibles como miniaturas.
- **`dictation-toggle`**: apagado por defecto. Al activarlo por primera vez, un diálogo explica si el audio sale del equipo y a qué servicio, y pide consentimiento explícito. Si el navegador no lo soporta, el botón se muestra deshabilitado con la explicación. Nunca falla en silencio.
- **`note-item`** (lista): fecha en `{typography.title-sm}` y las primeras 2 líneas en `{colors.body}`, con "Editada" si tiene historial. Al borrar se muestra "Archivar nota", con confirmación.

### Feedback
- **`flash-banner`**: debajo del encabezado de página, a todo el ancho del contenido, con `{rounded.lg}`, icono y texto en los colores semánticos. Tiene `role="status"` (éxito) o `role="alert"` (error). Los de éxito se cierran solos a los 6 s; los de error, nunca. **El layout base siempre renderiza los mensajes.**
- **`empty-state`**: ilustración de línea en navy y teal (estilo del logo), título en Newsreader 300, una frase y un CTA. Ej.: "Aún no tienes pacientes · Agrega el primero en menos de un minuto".
- **`confirm-dialog`**: título claro ("¿Archivar esta nota?"), consecuencia ("Podrás consultarla en el historial del expediente") y botones "Cancelar" (outline, con el foco inicial) y la acción.
- **`session-timeout-dialog`**: a 2 minutos de expirar, "Tu sesión se cerrará por inactividad en 1:59", con "Seguir trabajando" (primario) y "Cerrar sesión".
- **`skeleton`**: bloques `{colors.surface-strong}` con un pulso suave, en lugar de spinners de página completa.

### Badges
- **`badge-pill`**: `{colors.surface-strong}`, `{typography.caption-upper}`, `{rounded.pill}`, padding 4×10.
- **`badge-confidential`**: candado y "Confidencial" en `{colors.primary-soft}` / `{colors.primary}`. Va en el encabezado del expediente y en los PDF exportados.

### Landing
- **`hero-band`**: `{colors.canvas}` con un orbe `{colors.mist-teal}` y otro `{colors.mist-navy}` difuminados detrás del titular, que usa `{typography.display-xl}`.
  - Ejemplo de titular: "El expediente de tus pacientes, en orden y a salvo."
  - Subtítulo y dos CTAs.
- **`feature-card`**: 3 por fila. Icono de línea, título en Newsreader 300 y 2 líneas de texto. **Solo promete lo que existe**: si una función no está lista, no aparece.
- **`security-band`**: banda `{colors.surface-dark}` con texto blanco que explica, en lenguaje llano, el cifrado, la verificación en dos pasos y el aviso de privacidad.
- **`footer`**: 4 columnas con enlaces al aviso de privacidad, los términos y el contacto.

## Privacidad en la interfaz (obligatorio)

- **Títulos de pestaña (`<title>`) genéricos**: "Expediente · SigmundFiles", nunca el nombre del paciente. Los títulos quedan en el historial del navegador y en pantallas compartidas.
- **Sin datos del paciente en URLs**: solo identificadores opacos (ULID/UUID).
- **Sin datos clínicos en notificaciones, emails ni mensajes flash**: "Nota guardada", no "Nota de Juan Pérez guardada".
- **`privacy-mode`**: atajo y botón en el header que difumina (blur de 6px) nombres, fotos y contenido de notas, para cuando el paciente u otra persona puede ver la pantalla.
- **Autocompletado**: `autocomplete="off"` en los campos clínicos y los atributos correctos (`email`, `current-password`, `one-time-code`) en los de autenticación.
- **Nada de recursos de terceros** en las páginas autenticadas: fuentes, iconos, imágenes y scripts se sirven desde el propio dominio.

## Do's and Don'ts

### Do
- Usa `{colors.primary}` para el único CTA primario de cada pantalla.
- Usa Newsreader 300 en los títulos y deja que el aire haga el trabajo.
- Muestra siempre el resultado de cada acción (guardado, error, validación).
- Usa `{colors.accent-ink}` cuando el turquesa deba ser texto o icono funcional.
- Haz progresivo el alta de pacientes: nombre y contacto primero, lo demás después.

### Don't
- No uses `{colors.accent}` (#2AACC4) como texto, fondo de botón ni para comunicar estado.
- No pongas títulos en negrita ni uses más de dos familias tipográficas.
- No uses rojo para antecedentes médicos ni para nada que no sea un error.
- No uses cerebros, el símbolo Ψ, cabezas de perfil, piezas de rompecabezas ni corazones como iconografía.
- No uses los orbes atmosféricos dentro de la app.
- No cargues fuentes, iconos ni scripts desde CDNs de terceros.
- No muestres el nombre del paciente en `<title>`, URLs ni notificaciones.

## Responsive Behavior

| Nombre | Ancho | Cambios clave |
|---|---|---|
| Mobile | < 640px | Hero 56→34px; tarjetas en 1 columna; sidebar en drawer; las pestañas del expediente se vuelven scroll horizontal; botones primarios a todo el ancho. |
| Tablet | 640–1024px | Tarjetas en 2 columnas; sidebar colapsable a solo iconos (72px). |
| Desktop | 1024–1280px | Layout completo. |
| Wide | > 1280px | Columna de resumen junto al expediente; el contenido se limita a 1120px. |

### Touch Targets
- Mínimo 44×44px en todo lo interactivo; el segmented control usa 40px de alto con área táctil extendida.

## Accesibilidad
- Contraste WCAG AA en todo el texto (los valores de arriba ya están verificados).
- Todo funciona con teclado; el orden del foco sigue el orden visual; `:focus-visible` siempre se ve.
- Hay que respetar `prefers-reduced-motion`: sin animaciones de orbes ni skeletons pulsantes.
- `lang="es-MX"` en el `<html>`.

## Iteration Guide
1. Un componente a la vez.
2. Botones y badges en `{rounded.pill}`; tarjetas en `{rounded.xl}` o `{rounded.lg}`.
3. Usa siempre tokens (`{colors.*}`, `{spacing.*}`): **nunca hex sueltos** en plantillas. Los tokens viven como variables CSS en `static/css/tokens.css`.
4. Un solo archivo de estilos base más uno por componente. Nada de CSS en línea (rompe la CSP).
5. Cada componente nuevo se documenta con sus estados: default, hover, focus, disabled, error y vacío.

## Known Gaps
- Ilustraciones de estados vacíos: definido el estilo, pendientes los dibujos.
- Diseño del PDF de exportación del expediente: pendiente.
- Modo oscuro: fuera de alcance por ahora; `logo-on-dark.svg` ya existe para cuando se aborde.
