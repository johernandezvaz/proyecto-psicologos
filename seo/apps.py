from django.apps import AppConfig


class SeoConfig(AppConfig):
    """SEO y vista previa al compartir: URL base, metadatos, robots, sitemap y noindex.
    No toca datos clínicos: solo páginas públicas y cabeceras."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'seo'
