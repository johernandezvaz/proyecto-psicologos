# Dominio propio: pasos para cuando lo compremos

> Fecha: 2026-12-12. Hoy el sitio vive en la URL de Render que pongas en `SITE_URL`.
> Ninguna URL del sitio está escrita a mano: canonical, Open Graph, JSON-LD, robots.txt y sitemap.xml salen de `SITE_URL`.
> Cambiar de dominio es cambiar variables en Render, no código.

## Qué ya está listo (apagado)

- **`SITE_URL`**: la URL pública, sin barra final. Si falta con `DEBUG=False`, el log avisa una vez y se usa el host de cada petición.
- **`CANONICAL_HOST_REDIRECT`** (por defecto `False`): con `True`, cualquier host distinto del de `SITE_URL` responde con:
  - **301** a la misma ruta (con su query string) en `SITE_URL`;
  - **308** en POST y demás métodos, para que el navegador no pierda el envío.
- **`/healthz`**: responde `200 ok` antes que cualquier middleware.
  - No consulta la base de datos.
  - No valida el host.
  - No redirige a HTTPS ni al dominio canónico.
  - Es el `healthCheckPath` de `render.yaml`, así Render nunca marca el servicio como caído por una redirección.
- **El host de Render se mantiene permitido**: `RENDER_EXTERNAL_HOSTNAME` sigue en `ALLOWED_HOSTS`, así que `*.onrender.com` puede recibir la petición y redirigirla.

## Pasos

### 1. Configurar el dominio en Render

1. Render → servicio `sigmundfiles` → **Settings › Custom Domains** → **Add Custom Domain**. Agrega el dominio raíz (`midominio.mx`) y, si lo quieres, `www.midominio.mx`.
2. En tu proveedor de DNS, crea los registros que indica Render:
   - **ALIAS/ANAME** (o el **A** que te dé Render) para el dominio raíz;
   - **CNAME** a `sigmundfiles.onrender.com` para `www`.
3. Espera a que Render marque el dominio como **Verified** y emita el certificado (HTTPS). No continúes hasta que `https://midominio.mx/healthz` responda `ok`.
4. Elige una sola forma canónica (con o sin `www`). La otra se resolverá con la redirección del paso 3.

### 2. Cambiar las variables en Render (Environment)

| Variable | Valor nuevo |
|---|---|
| `SITE_URL` | `https://midominio.mx` (sin barra final) |
| `ALLOWED_HOSTS` | `midominio.mx,www.midominio.mx` (el de Render se agrega solo) |
| `CSRF_TRUSTED_ORIGINS` | `https://midominio.mx,https://www.midominio.mx` |

- Guarda y despliega.
- Comprueba en `https://midominio.mx/` (Ver código fuente) que `canonical` y `og:url` ya usan el dominio nuevo.
- Comprueba que `https://midominio.mx/robots.txt` apunta a `https://midominio.mx/sitemap.xml`.

### 3. Activar la redirección al dominio canónico

1. Pon `CANONICAL_HOST_REDIRECT=True` y despliega.
2. Comprueba:
   - `https://sigmundfiles.onrender.com/accounts/login/?next=/patients/` → **301** a `https://midominio.mx/accounts/login/?next=/patients/`;
   - `https://www.midominio.mx/` → **301** a `https://midominio.mx/` (si elegiste el dominio sin `www`);
   - `https://sigmundfiles.onrender.com/healthz` → **200** (sin redirección).
3. Las sesiones abiertas en el host viejo no se trasladan: las cookies son por dominio, así que cada usuario vuelve a iniciar sesión una vez. Avísalo si hay usuarios reales.
4. Los enlaces de recuperación de contraseña usan el host desde el que se pidieron; con la redirección activa, ese host siempre será el canónico.

### 4. Registrar el dominio en los buscadores

1. **Google Search Console** → Agregar propiedad:
   - *Dominio* (verificación por registro TXT en el DNS; la más completa), o
   - *Prefijo de URL* `https://midominio.mx/`, verificando con meta tag: copia solo el valor de `content` a la variable `GOOGLE_SITE_VERIFICATION` en Render y despliega. La meta sale únicamente en la landing.
2. En Search Console → **Sitemaps**, envía `https://midominio.mx/sitemap.xml`. Contiene solo la landing, el login y el registro.
3. **Bing Webmaster Tools**: importa la propiedad desde Search Console, o verifica con meta tag usando `BING_SITE_VERIFICATION`. Envía el mismo sitemap.
4. Si la URL de Render llegó a indexarse, la redirección 301 traslada la señal al dominio nuevo. No hace falta pedir que se borre.
5. Revisa con la herramienta **Inspección de URLs** que `/accounts/` y `/patients/` aparecen como bloqueadas por robots.txt o con `noindex`.

### 5. Después

- Revisa que la vista previa al compartir use el dominio nuevo, por ejemplo con el *Sharing Debugger* de Facebook o el *Post Inspector* de LinkedIn. Esas herramientas guardan la vista previa vieja en caché unos días; ahí puedes forzar que la vuelvan a leer.
- Si cambias la imagen para compartir: `python scripts/build_og_image.py`, y luego commit del PNG.
- Correo: al pasar a un proveedor transaccional con el dominio nuevo, configura SPF, DKIM y DMARC (ver `docs/SECURITY_CHECKLIST.md`, D2).
- HSTS ya está activo (1 año) en el host que responde. No actives *preload* hasta estar seguro de que todos los subdominios sirven HTTPS.
