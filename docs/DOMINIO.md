# Dominio propio: freudnote.com

> Fecha: 2026-12-18. Dominio comprado y verificado en Render. Sustituye a `sigmundfiles.com`; la marca también cambió, de SigmundFiles a FreudNote.
> **Forma canónica: `https://freudnote.com`** (sin www), la misma que eligió Render.
> Ninguna URL del sitio está escrita a mano en plantillas: canonical, Open Graph, JSON-LD, robots.txt y sitemap.xml salen de `SITE_URL`.

## Quién redirige qué

| Llega a | Lo redirige | A dónde |
|---|---|---|
| `www.freudnote.com` | **Render**, en su borde, antes de llegar a la app (Custom Domains: «redirects to freudnote.com») | `https://freudnote.com/…` |
| `sigmundfiles.onrender.com` | **La app** (`CanonicalHostMiddleware`, con `CANONICAL_HOST_REDIRECT=True`) | `https://freudnote.com/…` (301; 308 en POST) |
| `freudnote.com` | nadie: es el canónico | — |
| `…/healthz` en cualquier host | nadie: responde `200 ok` antes que cualquier middleware | — |

> **No cambies `SITE_URL` a `www` sin cambiar antes la redirección de Render.** Si Render manda `www` → sin www y la app manda sin www → `www`, el sitio queda en un bucle de redirecciones.
> Para pasar a `www`: en Render, quita los dominios y vuelve a agregar primero `www.freudnote.com` (Render redirige entonces el dominio raíz a `www`). Después cambia las tres variables de `render.yaml`.

## Qué está configurado en el repositorio

En `render.yaml`:

| Variable | Valor |
|---|---|
| `SITE_URL` | `https://freudnote.com` |
| `ALLOWED_HOSTS` | `freudnote.com,www.freudnote.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://freudnote.com,https://www.freudnote.com` |
| `CANONICAL_HOST_REDIRECT` | `"True"` |

Además:

- **Host de Render**: `RENDER_EXTERNAL_HOSTNAME` (`sigmundfiles.onrender.com`) se agrega solo a `ALLOWED_HOSTS` y a `CSRF_TRUSTED_ORIGINS`. Así puede recibir la petición y redirigirla.
- **`www` en las listas**: está por si Render dejara de redirigirlo; en ese caso, la app lo redirige al canónico.
- **Pruebas**: `seo/tests/test_domain.py` comprueba:
  - que `freudnote.com` se sirve y que `www` y el host de Render redirigen a él;
  - que canonical, robots.txt y sitemap usan el dominio;
  - que `render.yaml` no se contradice.

- **Desde el 2026-12-14, el host de `SITE_URL` se acepta solo** (se agrega a `ALLOWED_HOSTS` y a `CSRF_TRUSTED_ORIGINS` en `settings.py`). Basta con `SITE_URL` para servir el dominio.
- **Un host no permitido responde 400**, ya no 500: la página de error ya no vuelve a fallar al armar sus URLs.

### ¿Render lee `render.yaml`?

**Solo si el servicio se creó o se vinculó como Blueprint** (New › Blueprint). Si se creó como *Web Service* normal, Render **ignora** las variables de `render.yaml` y solo usa las del panel (Environment).

Eso pasó el 2026-12-14 con el dominio anterior: `sigmundfiles.com` respondía **500** porque en Render no existían `SITE_URL` ni `ALLOWED_HOSTS`. El log decía `Invalid HTTP_HOST header: 'sigmundfiles.com'`.

**Arreglo inmediato, en el panel de Render** (servicio › Environment):

| Variable | Valor | ¿Obligatoria? |
|---|---|---|
| `SITE_URL` | `https://freudnote.com` | **Sí.** Con ella el dominio ya responde. |
| `CANONICAL_HOST_REDIRECT` | `True` | Sí, para que `sigmundfiles.onrender.com` redirija al dominio. |
| `ALLOWED_HOSTS` | `freudnote.com,www.freudnote.com` | Opcional desde el cambio en `settings.py`. |
| `CSRF_TRUSTED_ORIGINS` | `https://freudnote.com,https://www.freudnote.com` | Opcional desde el cambio en `settings.py`. |

Guarda; Render vuelve a desplegar.

Mientras el servicio no sea Blueprint, **cada variable nueva de `render.yaml` hay que copiarla a mano al panel**. Revisa también `REQUIRE_2FA` y `CLOUDINARY_FOLDER`.

Para que Render sí lea el archivo: Blueprints › New Blueprint Instance › este repositorio, y vincula el servicio existente. A partir de ahí, un cambio hecho solo en el panel se pierde al sincronizar.

## Pasos

### 1. Dominios en Render ✅

- `freudnote.com` y `www.freudnote.com` están **Verified**.
- El 2026-12-18 `www.freudnote.com` ya respondía por HTTPS y `freudnote.com` también, con su certificado emitido.
- **Despliega estos cambios solo cuando el certificado de `freudnote.com` diga *Certificate Issued*.** Antes, la redirección mandaría a los usuarios de la URL de Render a un dominio sin HTTPS.
- Si tarda más de unas horas, revisa en el DNS que el dominio raíz no tenga registros **AAAA** ni otros **A** además del de Render, y que no haya un registro **CAA** que bloquee a la autoridad de certificados de Render.

### 2. Desplegar y comprobar

1. Pon las variables en el panel de Render si el servicio no es Blueprint (ver arriba). Haz commit y push del código.
2. Comprueba:
   - En `https://freudnote.com/` → Ver código fuente: `canonical` y `og:url` usan `https://freudnote.com/`.
   - `https://freudnote.com/robots.txt` termina en `Sitemap: https://freudnote.com/sitemap.xml`.
   - `https://sigmundfiles.onrender.com/accounts/login/?next=/patients/` → **301** a `https://freudnote.com/accounts/login/?next=/patients/`.
   - `https://www.freudnote.com/privacidad/` → termina en `https://freudnote.com/privacidad/`.
   - `https://sigmundfiles.onrender.com/healthz` → **200** (sin redirección).
   - Iniciar sesión en `https://freudnote.com/accounts/login/` funciona. Si sale un error de CSRF, revisa `CSRF_TRUSTED_ORIGINS`.
3. **Sesiones**: las abiertas en `sigmundfiles.onrender.com` no se trasladan, porque las cookies son por dominio. Cada usuario vuelve a iniciar sesión una vez; avísalo a los psicólogos de prueba.
4. **Enlaces de los correos** (recuperar contraseña, confirmar correo): usan el host desde el que se pidieron.
   - Con la redirección activa, ese host siempre será `freudnote.com`.
   - Los enlaces enviados antes desde el host de Render siguen funcionando: la redirección conserva la ruta.

### 3. Registrar el dominio en los buscadores

1. **Google Search Console** → Agregar propiedad. Hay dos opciones:
   - **Dominio** `freudnote.com`: se verifica con un registro TXT en el DNS y cubre los dos hosts. Es la opción más completa.
   - **Prefijo de URL** `https://freudnote.com/`: se verifica con meta tag. Copia solo el valor de `content` a `GOOGLE_SITE_VERIFICATION` y despliega. La meta sale únicamente en la landing.
2. En Search Console → **Sitemaps**, envía `https://freudnote.com/sitemap.xml`. Contiene la landing, el login, el registro, el aviso de privacidad y los términos.
3. **Bing Webmaster Tools**: importa la propiedad desde Search Console, o verifica con meta tag usando `BING_SITE_VERIFICATION`. Envía el mismo sitemap.
4. Si la URL de Render llegó a indexarse, la redirección 301 traslada la señal al dominio. No hace falta pedir que se borre.
5. Con la herramienta **Inspección de URLs**, revisa que `/accounts/` y `/patients/` aparezcan bloqueadas por robots.txt o con `noindex`.

### 4. Después

- **Vista previa al compartir**: revisa que use el dominio, por ejemplo con el *Sharing Debugger* de Facebook o el *Post Inspector* de LinkedIn. Esas herramientas guardan la vista previa vieja unos días; ahí puedes forzar que la vuelvan a leer.
- **Subdominio de Render**: puedes desactivar «Render Subdomain» en Custom Domains para que el servicio responda solo en `freudnote.com`.
  - **No lo hagas mientras dependas de la redirección**: con él desactivado, los enlaces viejos a `sigmundfiles.onrender.com` dejan de funcionar en vez de redirigir.
  - El health check de Render no depende de ese subdominio.
- **Correo con el dominio (Resend)**: `freudnote.com` está **Verified** en Resend (2026-12-18), región us-east-1, con rastreo de clics y aperturas **apagado** (no reescribe los enlaces de verificación ni rastrea a nadie).
  - Registros en GoDaddy (los agrega el enlace de un clic de Resend): DKIM `resend._domainkey` (TXT), SPF en `send` (MX y TXT) y `rsend` (CNAME). No tocan el registro raíz ni el `www`.
  - Recomendado: un DMARC propio en `_dmarc` (TXT), empezando con `v=DMARC1; p=none;` y endureciéndolo después.
  - Variables en Render: ver `docs/SECURITY_CHECKLIST.md`, D2.
- **HSTS**: ya está activo (1 año) en los hosts que responden. No actives *preload* ni `includeSubDomains` hasta estar seguro de que todos los subdominios de `freudnote.com` sirven HTTPS.
