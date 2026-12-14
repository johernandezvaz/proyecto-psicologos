# Dominio propio: sigmundfiles.com

> Fecha: 2026-12-14. Dominio comprado y verificado en Render.
> **Forma canónica: `https://sigmundfiles.com`** (sin www), la misma que eligió Render.
> Ninguna URL del sitio está escrita a mano en plantillas: canonical, Open Graph, JSON-LD, robots.txt y sitemap.xml salen de `SITE_URL`.

## Quién redirige qué

| Llega a | Lo redirige | A dónde |
|---|---|---|
| `www.sigmundfiles.com` | **Render**, en su borde, antes de llegar a la app (Custom Domains: «redirects to sigmundfiles.com») | `https://sigmundfiles.com/…` |
| `sigmundfiles.onrender.com` | **La app** (`CanonicalHostMiddleware`, con `CANONICAL_HOST_REDIRECT=True`) | `https://sigmundfiles.com/…` (301; 308 en POST) |
| `sigmundfiles.com` | nadie: es el canónico | — |
| `…/healthz` en cualquier host | nadie: responde `200 ok` antes que cualquier middleware | — |

> **No cambies `SITE_URL` a `www` sin cambiar antes la redirección de Render.** Si Render manda `www` → sin www y la app manda sin www → `www`, el sitio queda en un bucle de redirecciones.
> Para pasar a `www`: en Render, quita los dominios y vuelve a agregar primero `www.sigmundfiles.com` (Render redirige entonces el dominio raíz a `www`). Después cambia las tres variables de `render.yaml`.

## Qué está configurado en el repositorio

En `render.yaml`:

| Variable | Valor |
|---|---|
| `SITE_URL` | `https://sigmundfiles.com` |
| `ALLOWED_HOSTS` | `sigmundfiles.com,www.sigmundfiles.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://sigmundfiles.com,https://www.sigmundfiles.com` |
| `CANONICAL_HOST_REDIRECT` | `"True"` |

Además:

- **Host de Render**: `RENDER_EXTERNAL_HOSTNAME` (`sigmundfiles.onrender.com`) se agrega solo a `ALLOWED_HOSTS` y a `CSRF_TRUSTED_ORIGINS`. Así puede recibir la petición y redirigirla.
- **`www` en las listas**: está por si Render dejara de redirigirlo; en ese caso, la app lo redirige al canónico.
- **Pruebas**: `seo/tests/test_domain.py` comprueba:
  - que `sigmundfiles.com` se sirve y que `www` y el host de Render redirigen a él;
  - que canonical, robots.txt y sitemap usan el dominio;
  - que `render.yaml` no se contradice.

> Como las variables tienen `value` en `render.yaml`, **un cambio hecho solo en el panel de Render se pierde al sincronizar el Blueprint**. Para cambiarlas, edita `render.yaml`.

## Pasos

### 1. Dominios en Render ✅

- `sigmundfiles.com` y `www.sigmundfiles.com` están **Verified**.
- El certificado de `www` está emitido. **El de `sigmundfiles.com` estaba pendiente** (Certificate Pending) el 2026-12-14.
- **Despliega estos cambios solo cuando el certificado de `sigmundfiles.com` diga *Certificate Issued*.** Antes, la redirección mandaría a los usuarios de la URL de Render a un dominio sin HTTPS.
- Si tarda más de unas horas, revisa en el DNS que el dominio raíz no tenga registros **AAAA** ni otros **A** además del de Render, y que no haya un registro **CAA** que bloquee a la autoridad de certificados de Render.

### 2. Desplegar y comprobar

1. Haz commit y push. Render sincroniza `render.yaml` y despliega.
   - Si el servicio **no** se creó como Blueprint, pon a mano en Environment las cuatro variables de la tabla.
2. Comprueba:
   - En `https://sigmundfiles.com/` → Ver código fuente: `canonical` y `og:url` usan `https://sigmundfiles.com/`.
   - `https://sigmundfiles.com/robots.txt` termina en `Sitemap: https://sigmundfiles.com/sitemap.xml`.
   - `https://sigmundfiles.onrender.com/accounts/login/?next=/patients/` → **301** a `https://sigmundfiles.com/accounts/login/?next=/patients/`.
   - `https://www.sigmundfiles.com/privacidad/` → termina en `https://sigmundfiles.com/privacidad/`.
   - `https://sigmundfiles.onrender.com/healthz` → **200** (sin redirección).
   - Iniciar sesión en `https://sigmundfiles.com/accounts/login/` funciona. Si sale un error de CSRF, revisa `CSRF_TRUSTED_ORIGINS`.
3. **Sesiones**: las abiertas en `sigmundfiles.onrender.com` no se trasladan, porque las cookies son por dominio. Cada usuario vuelve a iniciar sesión una vez; avísalo a los psicólogos de prueba.
4. **Enlaces de los correos** (recuperar contraseña, confirmar correo): usan el host desde el que se pidieron.
   - Con la redirección activa, ese host siempre será `sigmundfiles.com`.
   - Los enlaces enviados antes desde el host de Render siguen funcionando: la redirección conserva la ruta.

### 3. Registrar el dominio en los buscadores

1. **Google Search Console** → Agregar propiedad. Hay dos opciones:
   - **Dominio** `sigmundfiles.com`: se verifica con un registro TXT en el DNS y cubre los dos hosts. Es la opción más completa.
   - **Prefijo de URL** `https://sigmundfiles.com/`: se verifica con meta tag. Copia solo el valor de `content` a `GOOGLE_SITE_VERIFICATION` y despliega. La meta sale únicamente en la landing.
2. En Search Console → **Sitemaps**, envía `https://sigmundfiles.com/sitemap.xml`. Contiene la landing, el login, el registro, el aviso de privacidad y los términos.
3. **Bing Webmaster Tools**: importa la propiedad desde Search Console, o verifica con meta tag usando `BING_SITE_VERIFICATION`. Envía el mismo sitemap.
4. Si la URL de Render llegó a indexarse, la redirección 301 traslada la señal al dominio. No hace falta pedir que se borre.
5. Con la herramienta **Inspección de URLs**, revisa que `/accounts/` y `/patients/` aparezcan bloqueadas por robots.txt o con `noindex`.

### 4. Después

- **Vista previa al compartir**: revisa que use el dominio, por ejemplo con el *Sharing Debugger* de Facebook o el *Post Inspector* de LinkedIn. Esas herramientas guardan la vista previa vieja unos días; ahí puedes forzar que la vuelvan a leer.
- **Subdominio de Render**: puedes desactivar «Render Subdomain» en Custom Domains para que el servicio responda solo en `sigmundfiles.com`.
  - **No lo hagas mientras dependas de la redirección**: con él desactivado, los enlaces viejos a `sigmundfiles.onrender.com` dejan de funcionar en vez de redirigir.
  - El health check de Render no depende de ese subdominio.
- **Correo con el dominio**: hoy los correos salen de Gmail. Al pasar a un proveedor transaccional con `@sigmundfiles.com`:
  - configura SPF, DKIM y DMARC en el DNS;
  - cambia `DEFAULT_FROM_EMAIL` y las `EMAIL_*` (ver `docs/SECURITY_CHECKLIST.md`, D2);
  - actualiza el proveedor de correo en el aviso de privacidad (`docs/MISSING_COMPLIANCE.md`, P12).
- **HSTS**: ya está activo (1 año) en los hosts que responden. No actives *preload* ni `includeSubDomains` hasta estar seguro de que todos los subdominios de `sigmundfiles.com` sirven HTTPS.
