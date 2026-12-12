"""Datos estructurados (JSON-LD, schema.org) de la landing.

Solo lo que existe: sin precios, ofertas ni calificaciones. Las URLs salen de SITE_URL.
"""
from django.templatetags.static import static
from django.urls import reverse

from seo.urls_absolute import absolute_url

DESCRIPTION = ('Expediente clínico para psicólogos: datos, historial médico, familia y notas de sesión '
               'de cada paciente en un solo lugar.')


def landing_graph(request=None):
    home = absolute_url(reverse('landing'), request)
    organization_id = f'{home}#organizacion'
    return {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'SoftwareApplication',
                'name': 'SigmundFiles',
                'applicationCategory': 'HealthApplication',
                'operatingSystem': 'Web',
                'url': home,
                'description': DESCRIPTION,
                'inLanguage': 'es-MX',
                'publisher': {'@id': organization_id},
            },
            {
                '@type': 'Organization',
                '@id': organization_id,
                'name': 'SigmundFiles',
                'url': home,
                'logo': absolute_url(static('img/brand/logo-512.png'), request),
            },
        ],
    }
