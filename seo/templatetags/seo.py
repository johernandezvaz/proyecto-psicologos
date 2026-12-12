"""Etiquetas de SEO: {% absolute_url %}, {% absolute_static %}, {% capture %} y {% landing_json_ld %}."""
import json

from django import template
from django.conf import settings
from django.templatetags.static import static
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from seo.structured_data import landing_graph
from seo.urls_absolute import absolute_url as build_absolute

register = template.Library()


@register.simple_tag(takes_context=True)
def absolute_url(context, path):
    return build_absolute(path, context.get('request'))


@register.simple_tag(takes_context=True)
def absolute_static(context, path):
    return build_absolute(static(path), context.get('request'))


class CaptureNode(template.Node):
    def __init__(self, nodelist, var):
        self.nodelist, self.var = nodelist, var

    def render(self, context):
        # Ya viene escapado por el autoescape de la plantilla; solo se compactan los espacios.
        context[self.var] = mark_safe(' '.join(self.nodelist.render(context).split()))
        return ''


@register.tag
def capture(parser, token):
    """{% capture as nombre %}…{% endcapture %}: guarda lo renderizado en una variable.

    Permite que el layout declare {% block title %} y similares (que cada página sobrescribe)
    y que includes/seo.html reciba ese texto ya resuelto para title, og:* y twitter:*.
    """
    bits = token.split_contents()
    if len(bits) != 3 or bits[1] != 'as':
        raise template.TemplateSyntaxError('Uso: {% capture as nombre %}…{% endcapture %}')
    nodelist = parser.parse(('endcapture',))
    parser.delete_first_token()
    return CaptureNode(nodelist, bits[2])


# Escapes que impiden cerrar el <script> desde los datos (los mismos que usa json_script de Django).
_JSON_SCRIPT_ESCAPES = {ord('>'): '\\u003E', ord('<'): '\\u003C', ord('&'): '\\u0026'}


@register.simple_tag(takes_context=True)
def landing_json_ld(context):
    """<script type="application/ld+json"> con el nonce de la CSP de esta petición.

    Se genera aquí y no en la plantilla: así ninguna plantilla contiene <script> en línea
    (sigmundfiles/tests_headers.py lo prohíbe) y el JSON siempre es válido y está escapado.
    """
    request = context.get('request')
    data = json.dumps(landing_graph(request), ensure_ascii=False, separators=(',', ':'))
    # str(): es un objeto perezoso; al leerlo, django-csp agrega ese nonce a la cabecera de esta respuesta.
    nonce = getattr(request, 'csp_nonce', None)
    nonce = str(nonce) if nonce is not None else ''
    return format_html('<script type="application/ld+json"{}>{}</script>',
                       format_html(' nonce="{}"', nonce) if nonce else '',
                       mark_safe(data.translate(_JSON_SCRIPT_ESCAPES)))


@register.inclusion_tag('includes/site_verification.html')
def site_verification():
    """Meta tags de verificación de Google y Bing (solo los que estén configurados)."""
    return {'google_site_verification': settings.GOOGLE_SITE_VERIFICATION,
            'bing_site_verification': settings.BING_SITE_VERIFICATION}
