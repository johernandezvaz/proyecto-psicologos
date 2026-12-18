# DESIGN.md — FreudNote (v2)

> Sistema de diseño de FreudNote, el expediente clínico para psicólogos.
> **v2 reemplaza a la v1.** Mantiene la marca (logo, azul marino y turquesa) y las reglas de privacidad y accesibilidad, pero cambia el carácter visual: de "editorial generado" a **cálido, humano y útil**, con la generosidad de un marketplace de consumo tipo Airbnb.
> Regla de oro: **se siente como un consultorio amable, no como una plantilla.** Calma y confidencialidad siguen por encima de cualquier efecto.

## Overview

FreudNote es una herramienta que un psicólogo abre diez veces al día entre sesiones. Tiene que sentirse **familiar y cercana**: lienzo blanco, mucho aire, tarjetas suaves, una sola familia tipográfica amigable y un solo color que invita a actuar.

- **Lienzo blanco** (`{colors.canvas}` #FFFFFF) con tinta casi negra con un toque azul (`{colors.ink}` #1C2230). Nunca negro puro.
- **Turquesa profundo** (`{colors.primary}` #0E6F82) es el único color de acción: el CTA principal, el botón de búsqueda, el estado seleccionado. Viene del turquesa del logo, oscurecido para que el texto blanco encima sea legible (5.8:1).
- **Azul marino** (`{colors.navy}` #1A3560) es el color de marca: logo, enlaces, navegación activa y la banda oscura de la landing.
- **Turquesa del logo** (`{colors.accent}` #2AACC4) y **arcilla** (`{colors.clay}`) son acentos cálidos solo para ilustraciones, gráficas y avatares. Nunca para texto.
- **Una sola familia: Figtree** (sans humanista, amigable) en pesos 400–700. El único momento serif es el wordmark del logo.
- La calidez viene de **ilustraciones hechas a mano, fotografía real y microcopy humano**, no de degradados ni efectos.

**Características clave:**
- Blanco + tinta + un solo turquesa de acción. La mayoría de las pantallas son 90% blanco y tinta, con uno o dos momentos de color.
- Títulos en Figtree 600–700, tamaños modestos. Nada de serif ligero gigante.
- Formas suaves: botones e inputs a 8px, tarjetas a 14px, buscador en píldora.
- Una sola sombra en todo el sistema.
- Listas densas y escaneables, como un marketplace: muchas tarjetas por pantalla, 16px entre ellas.
- **La privacidad es parte del diseño** (ver sección propia).

## Por qué no "parecer IA"

Estos rasgos delatan una interfaz genérica generada. **Están prohibidos:**

- Hero centrado con orbes o "nieblas" de color difuminadas detrás del titular.
- Titulares en serif ligera enorme con tracking negativo.
- Etiquetas diminutas en MAYÚSCULAS con mucho tracking sobre cada sección.
- Rejillas "bento" de tarjetas idénticas, cada una con un icono dentro de un cuadrito redondeado.
- Degradados, vidrio esmerilado (glassmorphism), brillos, emojis decorativos, destellos.
- Botones en píldora por todas partes.
- Microcopy corporativo: "potencia", "revoluciona", "experiencia sin fricción", "impulsado por IA".
- Imágenes generadas por IA (manos raras, consultorios irreales). Si no hay foto real, va una ilustración.

## Marca y logo

El símbolo no cambia respecto a la v1; el nombre es FreudNote (antes SigmundFiles). Archivos: `logo.svg`, `logo-on-dark.svg`, `logo-mono.svg`, `favicon.svg`, `favicon.ico`, `favicon-32.png`, `apple-touch-icon.png`, `icon-192.png`, `logo-512.png`.

- **Wordmark:** "FreudNote" en **Newsreader 400** (el único uso de serif en todo el sistema, como una firma), `{colors.navy}`, junto al símbolo. Alto del texto ≈ 45% del alto del símbolo.
- **Tamaño mínimo:** 24px de alto; por debajo de 48px, `favicon.svg`.
- **Espacio libre:** ¼ del alto del símbolo.
- `<img alt="FreudNote">`, o `alt=""` si va junto al wordmark.
- **No:** rotar, deformar, recolorear fuera de las 3 variantes, poner sobre fotos o sobre `{colors.primary}`.

## Colors

### Acción y marca
| Token | Valor | Uso |
|---|---|---|
| `{colors.primary}` | #0E6F82 | Turquesa profundo. CTA principal, botón de búsqueda, controles seleccionados, barra de progreso. Blanco encima: 5.8:1 |
| `{colors.primary-active}` | #0F5F70 | Hover y press del CTA (7.3:1) |
| `{colors.primary-soft}` | #E3F2F5 | Fondo de elemento seleccionado, chip activo, fila resaltada |
| `{colors.primary-disabled}` | #B9DCE3 | CTA deshabilitado |
| `{colors.navy}` | #1A3560 | Marca: logo, enlaces, ítem activo del menú, banda oscura de la landing. 12.2:1 sobre blanco |
| `{colors.navy-soft}` | #E8ECF3 | Fondos informativos, badge "Confidencial" |

### Acentos cálidos (solo decorativos)
| Token | Valor | Uso |
|---|---|---|
| `{colors.accent}` | #2AACC4 | Turquesa del logo. Rellenos de ilustraciones y gráficas. **Nunca texto ni fondo de botón** |
| `{colors.clay}` | #E9A07A | Arcilla. Calidez en ilustraciones y gráficas |
| `{colors.clay-ink}` | #A64B14 | Arcilla oscura, la única versión permitida como texto o marca con significado (5.4:1) |
| `{colors.sand}` | #F6EEDC | Fondo cálido de ilustraciones y estados vacíos |

### Superficies
| Token | Valor | Uso |
|---|---|---|
| `{colors.canvas}` | #FFFFFF | Fondo de toda página, pública y privada |
| `{colors.surface-soft}` | #F7F7F5 | Bandas alternas, fondo del buscador al enfocar, filas en hover |
| `{colors.surface-strong}` | #F0EFEC | Botones-icono circulares, encabezados de tabla, skeletons |
| `{colors.surface-dark}` | #1A3560 | Banda de seguridad en la landing |

### Líneas
| Token | Valor | Uso |
|---|---|---|
| `{colors.hairline}` | #E4E2DE | Borde de 1px por defecto: tarjetas, divisores, inputs |
| `{colors.hairline-soft}` | #EEECE9 | Divisores dentro de listas largas |
| `{colors.border-strong}` | #C9C6C0 | Inputs en hover, botón secundario |

### Texto
| Token | Valor | Uso |
|---|---|---|
| `{colors.ink}` | #1C2230 | Títulos y texto principal (15.9:1) |
| `{colors.body}` | #4A4F57 | Texto corrido largo (8.2:1) |
| `{colors.muted}` | #5E636B | Metadatos, fechas, subtítulos (6.0:1) |
| `{colors.muted-soft}` | #8B9097 | Solo placeholders y deshabilitado. Nunca información necesaria |
| `{colors.on-primary}` | #FFFFFF | Texto sobre turquesa profundo o azul marino |

### Semánticos
| Token | Texto | Fondo | Uso |
|---|---|---|---|
| `{colors.success}` | #1A7046 | #E8F5EE | Guardado, confirmaciones |
| `{colors.warning}` | #8A5300 | #FFF4E0 | Sesión por expirar, datos incompletos |
| `{colors.error}` | #B3261E | #FDECEC | Validación y errores de sistema |
| `{colors.info}` | #1A3560 | #E8ECF3 | Avisos neutros |

El estado nunca se comunica solo con color: siempre con icono y texto.

### Avatares (iniciales)
Cada paciente recibe un tinte estable (por hash de su id, nunca por su nombre), con texto en el tono oscuro de la misma familia:

| Tinte | Fondo | Texto |
|---|---|---|
| Turquesa | #E3F2F5 | #0F5F70 |
| Marino | #E8ECF3 | #1A3560 |
| Arcilla | #FBEDE4 | #8A3F14 |
| Salvia | #E8F2EC | #1A7046 |
| Arena | #F6EEDC | #6B4A00 |

### Escala del historial médico
| Valor | Etiqueta | Estilo |
|---|---|---|
| `N` | Nunca | `{colors.surface-strong}` + `{colors.body}` |
| `P` | Pasado | `{colors.sand}` + `{colors.clay-ink}` + icono de reloj |
| `A` | Presente | `{colors.primary-soft}` + `{colors.primary-active}` + punto sólido |

Sin rojo: un antecedente médico no es un error.

### Análisis de patrones
La tendencia de un tema **no es buena ni mala** (que "dormir" aumente puede ser preocupante), así que no se usa verde/rojo:

| Tendencia | Color | Señal adicional |
|---|---|---|
| En aumento | `{colors.primary}` #0E6F82 | Flecha ↑ y texto "En aumento" |
| A la baja | `{colors.clay-ink}` #A64B14 | Flecha ↓ y texto "A la baja" |
| Estable | `{colors.muted}` #5E636B | Guion y texto "Estable" |

Mapa de calor: escala de `{colors.primary-soft}` a `{colors.primary}`; celda vacía en `{colors.surface-soft}`.

## Typography

### Familias
- **Figtree** (OFL) para todo: títulos, cuerpo, botones, formularios. Pesos 400, 500, 600 y 700. Fallback: `system-ui, -apple-system, 'Segoe UI', sans-serif`.
- **Newsreader 400** solo en el wordmark.
- **Ambas autoalojadas** en `static/fonts/*.woff2`. Prohibido Google Fonts o cualquier CDN (filtran la IP del usuario y rompen la CSP).

### Jerarquía
| Token | Tamaño | Peso | Line height | Tracking | Uso |
|---|---|---|---|---|---|
| `{typography.display-xl}` | 44px | 700 | 1.15 | -0.5px | Titular del hero de la landing |
| `{typography.display-lg}` | 32px | 700 | 1.2 | -0.3px | Secciones de la landing |
| `{typography.stat}` | 48px | 700 | 1.05 | -0.5px | El único momento tipográfico "fuerte": cifras clave (sesiones, menciones) |
| `{typography.page-title}` | 26px | 600 | 1.25 | -0.2px | Título de página en la app ("Pacientes") |
| `{typography.patient-name}` | 22px | 600 | 1.25 | -0.1px | Nombre del paciente en el expediente |
| `{typography.section}` | 20px | 600 | 1.3 | 0 | Títulos de sección dentro de una página |
| `{typography.title-md}` | 16px | 600 | 1.35 | 0 | Títulos de tarjeta, nombre en la lista |
| `{typography.body-md}` | 16px | 400 | 1.5 | 0 | Texto por defecto |
| `{typography.body-note}` | 17px | 400 | 1.65 | 0 | Contenido de notas de sesión, máx. 70ch |
| `{typography.body-sm}` | 14px | 400 | 1.45 | 0 | Metadatos, ayudas de campo, fechas |
| `{typography.caption}` | 13px | 500 | 1.35 | 0 | Etiquetas de campo, pies de gráfica |
| `{typography.badge}` | 12px | 600 | 1.2 | 0 | Badges y chips. En minúsculas normales, nunca MAYÚSCULAS |
| `{typography.button}` | 16px | 600 | 1.25 | 0 | Botones |
| `{typography.nav}` | 15px | 500 | 1.3 | 0 | Menú lateral y navegación |

### Principios
- **Pesos modestos, tamaños modestos.** La jerarquía la dan el espacio, las fotos, las ilustraciones y la cifra grande, no titulares enormes.
- **Sentence case siempre.** Sin MAYÚSCULAS decorativas.
- Información clínica nunca por debajo de 14px.
- Fechas, edades y cifras con `font-variant-numeric: tabular-nums`.

## Layout

### Espaciado
- **Base:** 4px. Tokens: `{spacing.xxs}` 2 · `{spacing.xs}` 4 · `{spacing.sm}` 8 · `{spacing.md}` 12 · `{spacing.base}` 16 · `{spacing.lg}` 24 · `{spacing.xl}` 32 · `{spacing.xxl}` 48 · `{spacing.section}` 64.
- **Landing:** 64px entre bandas.
- **App:** 24px de padding de página en escritorio, 16px en móvil; 16px entre tarjetas de una lista; 24px dentro de tarjetas grandes.

### Rejilla
- Landing: máximo 1200px.
- App: menú lateral de 248px + contenido de hasta 1120px.
- Lista de pacientes: rejilla de tarjetas, 4 columnas en escritorio, 2 en tablet, 1 en móvil. Se reducen columnas, nunca se reacomodan filas.
- Expediente: 2 columnas en escritorio (contenido ~64% + columna de resumen fija ~32%, como la tarjeta de reserva de Airbnb); en móvil el resumen pasa arriba.
- Formularios: una columna de hasta 640px.

### Filosofía de espacio
"Encabezado abierto, contenido denso": aire generoso arriba de cada página y listas compactas y escaneables debajo. Cada pantalla responde una sola pregunta: ¿quién es?, ¿qué pasó la última vez?, ¿qué se repite?

## Elevation

Una sola sombra en todo el sistema:

`box-shadow: 0 0 0 1px rgba(28,34,48,0.04), 0 2px 6px rgba(28,34,48,0.06), 0 6px 16px rgba(28,34,48,0.08);`

- Se usa en: tarjetas al hover, el buscador, menús desplegables, el diálogo de sesión y los modales.
- Todo lo demás es plano: tarjetas en reposo con 1px `{colors.hairline}`.
- Modales: scrim `rgba(28,34,48,0.5)`.

## Shapes

| Token | Valor | Uso |
|---|---|---|
| `{rounded.xs}` | 4px | Tags inline, celdas del mapa de calor |
| `{rounded.sm}` | 8px | **Botones**, inputs, selects |
| `{rounded.md}` | 14px | **Tarjetas**, fotos, editor de notas |
| `{rounded.lg}` | 20px | Modales, paneles grandes, ilustraciones enmarcadas |
| `{rounded.full}` | 9999px | Buscador, chips, badges, avatares, botones-icono, días del calendario |

Sin esquinas duras en nada interactivo.

## Ilustración, fotografía e iconos (la parte "humana")

- **Ilustraciones** propias, estilo dibujado a mano: línea `{colors.navy}` de grosor constante y terminaciones redondeadas (como el logo), ligeramente irregular; rellenos planos de `{colors.accent}`, `{colors.clay}` y `{colors.sand}`. Escenas cotidianas del consultorio: una taza, una libreta, una planta, una ventana, una silla. **Sin personas dibujadas llorando, sin cerebros, sin Ψ.**
  - Usos: estados vacíos, bienvenida, éxito de onboarding, errores 404/500, landing.
  - Se guardan como SVG en `static/img/illustrations/`.
- **Fotografía** (solo landing): consultorios reales con luz natural, escritorios, manos escribiendo en una libreta. Fotos con licencia o propias. **Nunca rostros de pacientes, nunca fotos de "sesión de terapia" de stock, nunca imágenes generadas por IA.** Esquinas `{rounded.md}`.
- **Capturas del producto** en la landing, con datos ficticios, dentro de un marco simple con `{rounded.lg}` y la sombra del sistema.
- **Iconos:** de línea, 1.75px, terminaciones redondeadas (p. ej. Lucide), servidos como SVG local. En la navegación pueden llevar un pequeño relleno `{colors.accent}` al estar activos, como los iconos ilustrados de Airbnb.

## Voz y microcopy

- Tutea, en español de México, como un colega amable. Frases cortas y concretas.
- Saluda por el nombre y la hora: "Buenas tardes, Ana".
- Celebra con mesura: "Listo, nota guardada." Nada de signos de exclamación en mensajes del sistema.
- Errores: qué pasó y qué hacer. "No pudimos guardar la foto. Prueba con una imagen de menos de 5 MB."
- Estados vacíos como invitación: "Aquí verás a tus pacientes. Agrega el primero en menos de un minuto."
- Prohibido: "potencia", "revoluciona", "sin fricción", "IA", "por favor", "exitosamente".

## Components

### Navegación
- **`top-nav` (landing):** blanco, 72px, hairline inferior. Logo + wordmark a la izquierda; "Funciones · Seguridad · Precios" al centro; "Iniciar sesión" (`button-secondary`) y "Crear cuenta" (`button-primary`) a la derecha.
- **`sidebar` (app):** blanco, 248px, hairline a la derecha. Logo arriba. Ítems: Inicio, Pacientes, Perfil; abajo nombre y cédula del psicólogo y "Cerrar sesión" (formulario POST).
  - Ítem: icono 20px + `{typography.nav}`, `{colors.muted}`, 44px de alto, `{rounded.sm}`.
  - Activo: texto `{colors.ink}` 600, fondo `{colors.surface-soft}`, icono con relleno `{colors.accent}`.
  - Estado activo por sección (namespace de URL). En móvil: barra inferior fija con 4 iconos y etiqueta (patrón de app), o drawer.
- **`breadcrumbs`:** `{typography.body-sm}` `{colors.muted}`, nivel actual en `{colors.ink}`, con un botón-icono circular "←" (`icon-button-circle`) a la izquierda.

### Botones
- **`button-primary`:** `{colors.primary}`, texto blanco, `{typography.button}`, 48px de alto, padding 14×24, `{rounded.sm}`. Press: `{colors.primary-active}`. **Uno por pantalla.**
- **`button-secondary`:** blanco, 1px `{colors.ink}`, texto `{colors.ink}`, mismo tamaño y radio.
- **`button-text`:** texto `{colors.ink}` 600 subrayado; o `{colors.navy}` para enlaces dentro de texto.
- **`button-danger`:** secundario con borde y texto `{colors.error}`. Siempre abre confirmación.
- **`icon-button-circle`:** 36px, `{colors.surface-strong}`, icono `{colors.ink}`, `{rounded.full}`. Volver, cerrar, más opciones.
- **Focus visible:** anillo de 2px `{colors.ink}` con 2px de separación.
- **Cargando:** spinner + "Guardando…", deshabilitado para evitar doble envío.

### Búsqueda (firma visual)
- **`search-pill`:** en Pacientes, ancho completo hasta 720px, 56px de alto, blanco, `{rounded.full}`, hairline + la sombra del sistema. Icono de lupa a la izquierda, placeholder "Buscar por nombre", y a la derecha un **botón circular de 40px en `{colors.primary}`** con lupa blanca (el "orbe" de búsqueda). Debajo, chips de filtro: "Activos", "Archivados", "Con nota esta semana".
- **`chip`:** 32px, `{rounded.full}`, 1px `{colors.hairline}`, 13px/600; activo con 1px `{colors.ink}` y fondo `{colors.surface-soft}`.

### Formularios
- **`text-input`:** blanco, 1px `{colors.border-strong}`, `{rounded.sm}`, 52px de alto, padding 14×12. Label arriba en `{typography.caption}` `{colors.ink}`. En foco: borde de 2px `{colors.ink}`, sin halo de color.
- **`field`:** label, input y ayuda (`{typography.body-sm}` `{colors.muted}`). Obligatorio con "(obligatorio)"; opcional con "(opcional)".
- **`field-error`:** borde 2px `{colors.error}`, icono y mensaje debajo, `aria-describedby`. Resumen de errores arriba del formulario que recibe el foco. **Ningún error queda invisible.**
- **`segmented-nunca-pasado-presente`:** tres segmentos de 40px dentro de un contenedor `{rounded.full}` con hairline; el seleccionado toma el estilo de la escala médica. `radiogroup` accesible.
- **`date-picker`:** días como círculos de 40px; seleccionado en `{colors.ink}` con texto blanco; hoy con anillo de 1px. Para la fecha de sesión.
- **`photo-field`:** círculo de 96px con iniciales (tinte de avatar) o foto; "Subir foto" y "Quitar".

### Pacientes
- **`patient-card`:** blanco, `{rounded.md}`, 1px hairline, sombra solo al hover.
  - Arriba: avatar grande de 56px (foto o iniciales con tinte).
  - Nombre en `{typography.title-md}`; debajo, en `{colors.muted}`, "11 años · Última sesión hace 3 días".
  - Opcional: un chip con el tema en aumento del análisis ("Sueño ↑").
  - Nunca teléfono, correo ni dirección en la lista.
- **`patient-header`:** avatar de 72px, nombre en `{typography.patient-name}`, "11 años · Paciente desde mar 2026" en `{colors.muted}`, badge "Confidencial". Acciones: "Nueva nota" (primario), "Editar datos" (secundario) y un `icon-button-circle` con más opciones (Exportar PDF, Dar de baja).
- **`record-tabs`:** texto `{typography.nav}` `{colors.muted}`; activo en `{colors.ink}` 600 con subrayado de 2px `{colors.ink}` (como las pestañas de producto de Airbnb). Cada pestaña con su URL.
- **`summary-rail`:** columna derecha del expediente, tarjeta `{rounded.md}` con la sombra del sistema, sticky en escritorio. Contiene la cifra grande (`{typography.stat}`: "12 sesiones"), última sesión, temas en aumento y la barra de completitud (`{colors.primary}` sobre `{colors.surface-strong}`, "Expediente 60% completo · Falta: historial médico"), que invita y nunca bloquea.
- **`family-member-row`:** fila con avatar de iniciales de 40px, nombre, parentesco y edad; "Editar" y "Quitar" como `button-text`. Se agrega uno por uno.

### Notas de sesión
- **`note-list-item`:** como una reseña de Airbnb: fecha en `{typography.title-md}`, duración en `{colors.muted}`, tres líneas de vista previa en `{colors.body}` y "Leer nota" como `button-text`. Separadas por hairline, sin tarjeta.
- **`note-reader`:** columna de 70ch, `{typography.body-note}`, imagen adjunta en `{rounded.md}`. Barra superior con fecha, duración, "Editada" y acciones.
- **`note-editor`:** tarjeta `{rounded.md}`; fecha (date-picker) y duración arriba; textarea amplio en `{typography.body-note}`; estado "Borrador guardado · 10:42" en `{colors.muted}`; adjuntos como miniaturas `{rounded.sm}`.
- **`image-transcription`:** la imagen y la nota como pareja: dos columnas iguales desde 744px (imagen a la izquierda), apiladas en móvil con la imagen arriba. Igual en `note-editor` y en `note-reader`; con imagen, la página usa el ancho completo de contenido. Imagen en `{rounded.md}` con hairline, sin recortar.
  - "Leer texto de la imagen" es `button-secondary`; nunca se lee sin pedirlo. Mientras lee muestra el avance y se puede cancelar.
  - **Un solo campo:** el texto leído se agrega al final de "Nota", sin borrar lo ya escrito.
  - Siempre lleva el aviso de revisión (`{colors.warning}`) y no se guarda hasta marcar "Ya leí el texto y lo comparé con la imagen".
- **`dictation-toggle`:** apagado por defecto, con consentimiento explícito la primera vez. Sin soporte: deshabilitado con la explicación visible.

### Análisis de patrones
- **`theme-bubbles`:** SVG en tarjeta `{rounded.md}`; burbujas con relleno al 85% del color de tendencia, texto blanco 600, leyenda en texto debajo. Seleccionada: anillo de 3px `{colors.ink}`.
- **`theme-heatmap`:** celdas de 40×28px, `{rounded.xs}`, nombres de tema a la izquierda en `{typography.body-sm}`.
- **`theme-detail`:** cifra grande (`{typography.stat}`) con las menciones, tendencia con flecha y texto, y fragmentos en `{typography.body-note}` con fecha y enlace "Leer nota".
- Texto fijo al pie: "Las frecuencias ayudan a notar patrones; la interpretación clínica es tuya."

### Feedback
- **`toast`:** abajo al centro, `{colors.ink}` con texto blanco, `{rounded.sm}`, icono y acción opcional ("Deshacer"). Éxito: se cierra a los 6 s. Errores: **banner** persistente arriba del contenido con los colores semánticos.
- **`empty-state`:** ilustración de 160px, título en `{typography.section}`, una frase y un CTA.
- **`confirm-dialog`:** `{rounded.lg}`, título claro, consecuencia, "Cancelar" (secundario, con el foco) y la acción.
- **`session-timeout-dialog`:** "Tu sesión se cerrará por inactividad en 1:59", "Seguir trabajando" (primario) y "Cerrar sesión".
- **`skeleton`:** bloques `{colors.surface-strong}` con las formas reales de las tarjetas.

### Badges
- **`badge`:** `{rounded.full}`, `{typography.badge}`, padding 4×10, fondo `{colors.surface-strong}` o el tinte semántico.
- **`badge-confidential`:** candado + "Confidencial" en `{colors.navy-soft}` / `{colors.navy}`.

### Landing
- **`hero`:** **alineado a la izquierda**, sin orbes. Titular en `{typography.display-xl}` ("El expediente de tus pacientes, en orden y a salvo."), subtítulo en `{typography.body-md}` `{colors.body}`, "Crear cuenta" (primario) y "Ver cómo funciona" (secundario). A la derecha, una captura real del expediente con datos ficticios o una foto real de consultorio.
- **`feature-row`:** filas alternas de texto + captura o ilustración (no rejillas bento). Una por función real: expediente, notas y dictado, **análisis de patrones**, seguridad.
- **`security-band`:** `{colors.surface-dark}` con texto blanco y una ilustración; explica en lenguaje llano la verificación en dos pasos, las imágenes privadas y el aviso de privacidad.
- **`footer`:** blanco, 3–4 columnas de enlaces, línea legal en `{typography.body-sm}` `{colors.muted}`.
- **Capturas:** las genera `scripts/build_landing_capture.py` (Pillow + Figtree, datos ficticios) en `static/img/landing/*.webp` al doble de su tamaño en pantalla. Si cambia una pantalla, regenera y actualiza `width`/`height` en `landing.html`. La del hero no lleva `loading="lazy"`; las demás sí.
- **Imagen para compartir:** `scripts/build_og_image.py` arma `og-image.png` (1200×630, < 300 KB) con el titular real y la captura del hero; córrelo después del script de capturas.
- La fila de **análisis de patrones** se agrega cuando la función se anuncie; mientras tanto la landing no la menciona.

## Privacidad en la interfaz (obligatorio, sin cambios)

- `<title>` genérico ("Expediente · FreudNote"), nunca con el nombre del paciente.
- Sin datos del paciente en URLs: solo identificadores opacos.
- Sin datos clínicos en notificaciones, correos ni toasts: "Nota guardada", no "Nota de Juan Pérez guardada".
- **`privacy-mode`:** botón y atajo que difuminan (blur de 6px) nombres, fotos, avatares y contenido de notas.
- `autocomplete="off"` en campos clínicos; atributos correctos en autenticación.
- Nada de recursos de terceros en páginas autenticadas.
- El tinte del avatar se calcula por id, no por nombre.

## Accesibilidad

- Contraste WCAG AA en todo el texto (valores de este documento verificados).
- Todo funciona con teclado; el orden del foco sigue el visual; `:focus-visible` siempre visible.
- `prefers-reduced-motion`: sin animaciones en burbujas, skeletons ni toasts.
- Gráficas con tabla equivalente para lectores de pantalla.
- `lang="es-MX"`.
- Áreas táctiles de mínimo 44×44px.

## Responsive

| Nombre | Ancho | Cambios clave |
|---|---|---|
| Mobile | < 744px | Menú en barra inferior o drawer; tarjetas de pacientes en 1 columna; el resumen del expediente sube arriba de las pestañas; las pestañas hacen scroll horizontal; buscador a todo el ancho; botones primarios a todo el ancho. |
| Tablet | 744–1128px | Tarjetas en 2 columnas; menú lateral colapsable a solo iconos (72px). |
| Desktop | 1128–1440px | Layout completo; expediente en 2 columnas con resumen sticky. |
| Wide | > 1440px | Contenido limitado a 1120px (app) y 1200px (landing). |

## Do's and Don'ts

### Do
- Un solo `button-primary` turquesa por pantalla.
- Deja que el blanco, las fotos reales y las ilustraciones den la calidez.
- Usa la cifra grande (`{typography.stat}`) para el dato más importante de cada pantalla, y solo para ese.
- Muestra siempre el resultado de cada acción.
- Usa tokens (variables CSS en `static/css/tokens.css`), nunca hex sueltos en plantillas.

### Don't
- Nada de la lista de "Por qué no parecer IA".
- No uses `{colors.accent}` ni `{colors.clay}` como texto o fondo de botón.
- No uses verde/rojo para tendencias del análisis ni rojo para antecedentes médicos.
- No uses cerebros, Ψ, cabezas de perfil, piezas de rompecabezas ni corazones.
- No cargues fuentes, iconos ni scripts desde CDNs.
- No muestres el nombre del paciente en `<title>`, URLs ni notificaciones.

## Iteration Guide

1. Un componente a la vez; documenta sus estados (default, hover, focus, disabled, error, vacío, cargando).
2. Botones e inputs a 8px; tarjetas a 14px; píldora solo para buscador, chips, badges y avatares.
3. Tokens siempre; nada de CSS en línea (rompe la CSP).
4. Antes de dar por terminado un componente, revísalo contra la lista de "Por qué no parecer IA".

## Known Gaps

- Ilustraciones: estilo definido, dibujos pendientes (empezar por estados vacíos, 404 y bienvenida).
- Fotografía de la landing: pendiente conseguir fotos reales con licencia.
- Modo oscuro: fuera de alcance.