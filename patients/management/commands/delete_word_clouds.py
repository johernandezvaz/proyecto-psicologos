"""Uso único: borra en Cloudinary las nubes de palabras que dejó la función ya eliminada (U5, T12).

Ejecútalo una vez, después de aplicar la migración 0005, en el entorno con las credenciales reales:
    python manage.py delete_word_clouds          # muestra qué haría
    python manage.py delete_word_clouds --yes    # borra <CLOUDINARY_FOLDER>/word_clouds/
"""
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError

SUBFOLDER = 'word_clouds'


class Command(BaseCommand):
    help = 'Borra en Cloudinary la carpeta word_clouds/ (nubes de palabras ya sin uso).'

    def add_arguments(self, parser):
        parser.add_argument('--yes', action='store_true', help='Confirma el borrado.')

    def handle(self, *args, **options):
        if not settings.USE_CLOUDINARY or not hasattr(default_storage, 'delete_folder'):
            raise CommandError('Cloudinary no está configurado (faltan las variables CLOUDINARY_*).')
        target = f"{settings.CLOUDINARY['folder']}/{SUBFOLDER}/"
        if not options['yes']:
            self.stdout.write(f'Se borraría todo lo que hay en {target}. Repite con --yes para hacerlo.')
            return
        deleted = default_storage.delete_folder(SUBFOLDER)
        self.stdout.write(self.style.SUCCESS(f'Borrados {deleted} recurso(s) de {target}.'))
