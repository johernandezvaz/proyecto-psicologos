"""Variables de plantilla comunes al layout de la app."""

# Sección del sidebar a la que pertenece cada ruta (DESIGN.md › sidebar: el estado
# activo se calcula por sección, no por coincidencia de texto en el nombre).
NAV_SECTIONS = {
    'dashboard': 'home',
    'patient_list': 'patients',
    'patient_create': 'patients',
    'patient_detail': 'patients',
    'patient_edit': 'patients',
    'patient_notes': 'patients',
    'note_create': 'patients',
    'note_edit': 'patients',
    'note_archive': 'patients',
    'profile': 'profile',
    'profile_edit': 'profile',
    'password_change': 'profile',
}


def navigation(request):
    match = getattr(request, 'resolver_match', None)
    url_name = match.url_name if match else None
    return {'nav_section': NAV_SECTIONS.get(url_name)}
