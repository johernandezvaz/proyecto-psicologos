"""Archivos subidos ligados a filas de la base: quién los usa y cómo borrarlos sin dejar huérfanos (T9).

Al borrar una fila (también en cascada, p. ej. un paciente con sus notas) Django no borra el archivo.
Las señales de abajo lo borran cuando la transacción se confirma; lo que se escape (fotos reemplazadas
o quitadas, borrados fallidos) lo encuentra el comando `cleanup_orphan_media`.

Las tablas Historical* de simple-history no cuentan como referencia: una foto quitada o reemplazada
se considera huérfana y se borra, aunque el historial conserve su nombre.
"""
import logging

from django.apps import apps
from django.db import models, transaction
from django.db.models.signals import post_delete

logger = logging.getLogger(__name__)


def file_fields_by_model():
    """{modelo: [campos de archivo]} de los modelos vivos (sin las tablas Historical*)."""
    result = {}
    for model in apps.get_models():
        if hasattr(model, 'instance_type'):  # modelo histórico de simple-history
            continue
        fields = [f for f in model._meta.get_fields() if isinstance(f, models.FileField)]
        if fields:
            result[model] = fields
    return result


def referenced_names():
    """Nombres de archivo que alguna fila viva usa hoy."""
    names = set()
    for model, fields in file_fields_by_model().items():
        for field in fields:
            names.update(
                model._default_manager.exclude(**{f'{field.name}__isnull': True})
                .exclude(**{field.name: ''})
                .values_list(field.name, flat=True)
            )
    return names


def _delete_quietly(storage, name):
    try:
        storage.delete(name)
    except Exception:  # noqa: BLE001 - no debe romper el borrado; lo recoge cleanup_orphan_media
        logger.exception('No se pudo borrar un archivo subido; cleanup_orphan_media lo recogerá.')


def delete_files_on_delete(sender, instance, **kwargs):
    for field in file_fields_by_model().get(sender, []):
        file = getattr(instance, field.name)
        if file and file.name:
            storage, name = file.storage, file.name
            # Solo si la transacción se confirma: un rollback no debe dejar filas sin su archivo.
            transaction.on_commit(lambda storage=storage, name=name: _delete_quietly(storage, name))


def connect_signals():
    for model in file_fields_by_model():
        post_delete.connect(delete_files_on_delete, sender=model,
                            dispatch_uid=f'delete_files_{model._meta.label_lower}')
