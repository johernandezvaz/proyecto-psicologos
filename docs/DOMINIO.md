# Dominio propio: www.sigmundfiles.com

> Fecha: 2026-12-14. El dominio ya está comprado.
> **Forma canónica: `https://www.sigmundfiles.com`** (con www). `sigmundfiles.com` y la URL de Render (`*.onrender.com`) redirigen a ella.
> Ninguna URL del sitio está escrita a mano en plantillas: canonical, Open Graph, JSON-LD, robots.txt y sitemap.xml salen de `SITE_URL`.

## Qué ya está configurado en el repositorio

En `render.yaml`:

| Variable | Valor |
|---|---|
| `SITE_URL` | `https://www.sigmundfiles.com` |
| `ALLOWED_HOSTS` | `www.sigmundfiles.com,sigmundfiles.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://www.sigmundfiles.com,https://sigmundfiles.com` |
| `CANONICAL_HOST_REDIRECT` | `"False"`: se cambia a `"True"` en el paso 3, cuando el DNS ya funcione. |

Además:

- **El host de Render sigue permitido**: `RENDER_EXTERNAL_HOSTNAME` se agrega solo a `ALLOWED_HOSTS` y a `CSRF_TRUSTED_ORIGINS`, para poder recibir la petición y redirigirla.
- **`CANONICAL_HOST_REDIRECT=True`**: cualquier host distinto de `www.sigmundfiles.com` responde con:
  - **301** a la misma ruta (con su query string) en `https://www.sigmundfiles.com`;
  - **308** en POST y demás métodos, para que el navegador no pierda el envío.
- **`/healthz`** responde `200 ok` antes que cualquier middleware:
  - no consulta la base de datos;
  - no valida el host;
  - no redirige a HTTPS ni al dominio canónico.
  - Es el `healthCheckPath` de `render.yaml`, así que Render nunca marca el servicio como caído por una redirección.
- **Pruebas**: `seo/tests/test_domain.py` comprueba:
  - que `www` se sirve y que los otros dos hosts redirigen;
  - que canonical, robots.txt y sitemap usan el dominio;
  - que `render.yaml` no se contradice (los hosts de `ALLOWED_HOSTS` y los orígenes de `CSRF_TRUSTED_ORIGINS` coinciden con `SITE_URL`).

> Como ahora las variables tienen `value` en `render.yaml`, **un cambio hecho solo en el panel de Render se pierde al sincronizar el Blueprint**. Para cambiarlas, edita `render.yaml`.

## Pasos manuales

### 1. Agregar el dominio en Render

1. Render → servicio `sigmundfiles` → **Settings › Custom Domains** → **Add Custom Domain**. Agrega `www.sigmundfiles.com` y también `sigmundfiles.com`.
2. En el proveedor donde compraste el dominio (DNS), crea los registros que **Render te indique en esa pantalla**:
   - para `www`: un **CNAME** a la URL `*.onrender.com` del servicio;
   - para el dominio raíz `sigmundfiles.com`: el registro **A** (o ALIAS/ANAME) que indique Render.
3. Si el dominio tiene registros **AAAA** (IPv6) del proveedor (por ejemplo, de una página de estacionamiento), bórralos: Render los pide quitar para verificar.
4. Espera a que Render marque **los dos** como **Verified** y emita los certificados. Puede tardar desde minutos hasta unas horas, según el DNS.
5. No sigas hasta que `https://www.sigmundfiles.com/healthz` y `https://sigmundfiles.com/healthz` respondan `ok`.

### 2. Desplegar la configuración del repositorio

1. Haz commit y push de estos cambios. Render sincroniza `render.yaml` y despliega.
2. Si el servicio **no** se creó como Blueprint, pon a mano en Environment las tres variables de la tabla de arriba.
3. Comprueba:
   - En `https://www.sigmundfiles.com/` → Ver código fuente: `canonical` y `og:url` usan `https://www.sigmundfiles.com/`.
   - `https://www.sigmundfiles.com/robots.txt` termina en `Sitemap: https://www.sigmundfiles.com/sitemap.xml`.
   - Puedes iniciar sesión en `https://www.sigmundfiles.com/accounts/login/`. Si sale error de CSRF, revisa `CSRF_TRUSTED_ORIGINS`.

### 3. Activar la redirección al dominio canónico

1. En `render.yaml`, cambia `CANONICAL_HOST_REDIRECT` a `"True"`, haz commit y push.
2. Comprueba:
   - `https://sigmundfiles.com/accounts/login/?next=/patients/` → **301** a `https://www.sigmundfiles.com/accounts/login/?next=/patients/`;
   - la URL `*.onrender.com` → **301** a `https://www.sigmundfiles.com/…`;
   - `https://<servicio>.onrender.com/healthz` → **200** (sin redirección).
3. Las sesiones abiertas en el host viejo no se trasladan: las cookies son por dominio, así que cada usuario vuelve a iniciar sesión una vez. Avísalo a los psicólogos de prueba.
4. Los enlaces de los correos (recuperar contraseña, confirmar correo) usan el host desde el que se pidieron. Con la redirección activa, ese host siempre será `www.sigmundfiles.com`.
   - Los enlaces enviados **antes** desde el host de Render siguen funcionando: la redirección conserva la ruta.

### 4. Registrar el dominio en los buscadores

1. **Google Search Console** → Agregar propiedad. Hay dos opciones:
   - **Dominio** `sigmundfiles.com`: se verifica con un registro TXT en el DNS y cubre `www` y el dominio sin www. Es la opción más completa.
   - **Prefijo de URL** `https://www.sigmundfiles.com/`: se verifica con meta tag. Copia solo el valor de `content` a `GOOGLE_SITE_VERIFICATION` en Render y despliega. La meta sale únicamente en la landing.
2. En Search Console → **Sitemaps**, envía `https://www.sigmundfiles.com/sitemap.xml`. Contiene la landing, el login, el registro, el aviso de privacidad y los términos.
3. **Bing Webmaster Tools**: importa la propiedad desde Search Console, o verifica con meta tag usando `BING_SITE_VERIFICATION`. Envía el mismo sitemap.
4. Si la URL de Render llegó a indexarse, la redirección 301 traslada la señal al dominio nuevo. No hace falta pedir que se borre.
5. Con la herramienta **Inspección de URLs**, revisa que `/accounts/` y `/patients/` aparezcan bloqueadas por robots.txt o con `noindex`.

### 5. Después

- **Vista previa al compartir**: revisa que use el dominio nuevo, por ejemplo con el *Sharing Debugger* de Facebook o el *Post Inspector* de LinkedIn. Esas herramientas guardan la vista previa vieja unos días; ahí puedes forzar que la vuelvan a leer.
- **Correo con el dominio**: hoy los correos salen de Gmail. Al pasar a un proveedor transaccional con `@sigmundfiles.com`:
  - configura SPF, DKIM y DMARC en el DNS;
  - cambia `DEFAULT_FROM_EMAIL` y las `EMAIL_*` (ver `docs/SECURITY_CHECKLIST.md`, D2);
  - actualiza el proveedor de correo en el aviso de privacidad (`docs/MISSING_COMPLIANCE.md`, P12).
- **HSTS**: ya está activo (1 año) en los hosts que responden. No actives *preload* ni `includeSubDomains` hasta estar seguro de que todos los subdominios de `sigmundfiles.com` sirven HTTPS.
