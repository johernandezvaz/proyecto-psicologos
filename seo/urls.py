from django.contrib.sitemaps.views import sitemap
from django.urls import path
from django.views.decorators.cache import cache_control

from seo import views
from seo.sitemaps import SITEMAPS

urlpatterns = [
    path('robots.txt', views.robots_txt, name='robots_txt'),
    path('sitemap.xml', cache_control(max_age=60 * 60 * 24, public=True)(sitemap),
         {'sitemaps': SITEMAPS}, name='sitemap'),
]
