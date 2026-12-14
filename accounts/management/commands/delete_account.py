"""Borra una cuenta de prueba que no tiene expedientes (no hay /admin ni Shell en Render).

    python manage.py delete_account correo@ejemplo.com            # solo muestra qué se borraría
    python manage.py delete_account correo@ejemplo.com --confirm  # borra

Reglas:
- Nada clínico se borra: si la cuenta tiene pacientes (aunque estén dados de baja), se niega.
- No borra superusuarios.
- Se borra la cuenta y lo que solo existe por ella: aceptaciones del aviso, códigos de
  recuperación, dispositivos de 2 pasos, temas y términos ignorados.
- Se conservan los registros de auditoría: la bitácora de accesos (AccessLog es de solo
  agregar) y los inicios de sesión de django-axes.
Nunca imprime datos de la cuenta además del correo que se le pasó.
"""
from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, transaction
from django.db.models.deletion import Collector

from accounts.models import Psychologist


class Command(BaseCommand):
    help = 'Borra una cuenta sin expedientes. Sin --confirm solo muestra qué se borraría.'

    def add_arguments(self, parser):
        parser.add_argument('email')
        parser.add_argument('--confirm', action='store_true', help='Borra de verdad (no se puede deshacer).')

    def handle(self, *args, email, confirm, **options):
        user = Psychologist.objects.filter(email__iexact=email.strip()).first()
        if user is None:
            raise CommandError('No hay ninguna cuenta con ese correo.')
        if user.is_superuser:
            raise CommandError('Es un superusuario: no se borra con este comando.')
        patients = user.patients.count()
        if patients:
            raise CommandError(
                f'La cuenta tiene {patients} paciente{"s" if patients != 1 else ""}: '
                'nada clínico se borra (NOM-004). No se borró nada.')

        collector = Collector(using=DEFAULT_DB_ALIAS)
        collector.collect([user])
        counts = Counter()
        for model, objects in collector.data.items():
            counts[model._meta.verbose_name_plural] += len(objects)
        for qs in collector.fast_deletes:
            total = qs.count()
            if total:
                counts[qs.model._meta.verbose_name_plural] += total

        self.stdout.write('Se borraría:' if not confirm else 'Se borra:')
        for name, total in sorted(counts.items()):
            self.stdout.write(f'  - {name}: {total}')

        if not confirm:
            self.stdout.write(self.style.WARNING('Simulación: no se borró nada. Repite con --confirm para borrar.'))
            return
        with transaction.atomic():
            user.delete()
        self.stdout.write(self.style.SUCCESS('Cuenta borrada.'))
