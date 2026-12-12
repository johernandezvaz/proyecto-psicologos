"""Cabecera Permissions-Policy (Django no la incluye). Se configura con PERMISSIONS_POLICY en settings."""
from django.conf import settings


class PermissionsPolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.header = ', '.join(f'{feature}={allow}' for feature, allow in settings.PERMISSIONS_POLICY.items())

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault('Permissions-Policy', self.header)
        return response
