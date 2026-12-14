"""Rutas del proyecto. /admin/ solo se monta con ADMIN_ENABLED=True (por defecto, no)."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from accounts.views.landing import LandingView
from accounts.views.legal import PrivacyView, TermsView

urlpatterns = [
    path('', LandingView.as_view(), name='landing'),
    path('privacidad/', PrivacyView.as_view(), name='privacy'),
    path('terminos/', TermsView.as_view(), name='terms'),
    path('', include('seo.urls')),
    path('accounts/', include('accounts.urls')),
    path('patients/', include('patients.urls')),
]

if settings.ADMIN_ENABLED:
    urlpatterns.append(path('admin/', admin.site.urls))

# Solo con DEBUG=True (static() no hace nada en producción) y sin Cloudinary.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
