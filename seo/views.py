from django.http import HttpResponse
from django.urls import NoReverseMatch, reverse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

from seo.urls_absolute import absolute_url


def _admin_path():
    try:
        return reverse('admin:index')
    except NoReverseMatch:  # /admin/ solo se monta con ADMIN_ENABLED=True
        return '/admin/'


@require_GET
@cache_control(max_age=60 * 60 * 24, public=True)
def robots_txt(request):
    # "$" ancla el final (Google y Bing): /accounts/login/verify/ y similares siguen bloqueadas.
    # Los Allow van antes que el Disallow para los lectores que aplican la primera regla que coincide.
    lines = [
        'User-agent: *',
        'Allow: /',
        f'Allow: {reverse("login")}$',
        f'Allow: {reverse("register")}$',
        f'Disallow: {reverse("dashboard")}',
        f'Disallow: {reverse("patient_list")}',
        f'Disallow: {_admin_path()}',
        '',
        f'Sitemap: {absolute_url(reverse("sitemap"), request)}',
    ]
    return HttpResponse('\n'.join(lines) + '\n', content_type='text/plain; charset=utf-8')
