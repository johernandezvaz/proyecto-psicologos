"""Lista (y con --delete borra) los recursos de Cloudinary que ninguna fila de la base usa (T9).

Cuenta como uso cualquier fila viva **o del historial** (tablas Historical*): una imagen reemplazada
o quitada sigue siendo parte del expediente y nunca se borra (ver patients/media.py).
"""
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError

from patients.media import referenced_names


class Command(BaseCommand):
    help = 'Lista los archivos de Cloudinary sin fila en la base; con --delete los borra.'

    def add_arguments(self, parser):
        parser.add_argument('--delete', action='store_true', help='Borra los huérfanos encontrados.')
        parser.add_argument(
            '--min-age-hours', type=int, default=24,
            help='Ignora recursos más recientes (una subida puede ir por delante de su fila). Por defecto 24.',
        )

    def handle(self, *args, **options):
        if not settings.USE_CLOUDINARY or not hasattr(default_storage, 'list_resources'):
            raise CommandError('Cloudinary no está configurado (faltan las variables CLOUDINARY_*).')

        cutoff = datetime.now(timezone.utc) - timedelta(hours=options['min_age_hours'])
        used = referenced_names()
        orphans = [
            r['name'] for r in default_storage.list_resources()
            if r['name'] not in used and _created_before(r['created_at'], cutoff)
        ]

        for name in orphans:
            self.stdout.write(name)
        self.stdout.write(f'{len(orphans)} recurso(s) sin fila en la base ni en el historial.')

        if orphans and options['delete']:
            default_storage.delete_many(orphans)
            self.stdout.write(self.style.SUCCESS(f'Borrados {len(orphans)} recurso(s).'))
        elif orphans:
            self.stdout.write('Ejecuta de nuevo con --delete para borrarlos.')


def _created_before(created_at, cutoff):
    if not created_at:
        return True
    return datetime.fromisoformat(created_at.replace('Z', '+00:00')) < cutoff
