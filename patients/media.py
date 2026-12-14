"""Archivos subidos ligados a filas de la base: quién los usa y cómo borrarlos sin dejar huérfanos (T9).

Regla (CLAUDE.md): nada clínico se borra. Las imágenes forman parte del expediente (NOM-004), así que
un archivo **no se borra mientras alguna fila lo referencie**, viva o del historial (tablas Historical*
de simple-history). Una foto reemplazada o quitada sigue referenciada por su versión anterior en el
historial: se conserva y se puede ver desde «Historial de cambios».

- Al borrar una fila, la señal de abajo borra su archivo solo si, al confirmar la transacción, ya no lo
  referencia nada (en la práctica, nunca para los modelos con historial).
- `cleanup_orphan_media` solo borra lo que no aparece en ninguna tabla: subidas abandonadas, borrados
  fallidos, restos de funciones eliminadas.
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


def _models_with_history(model):
    """El modelo vivo y, si tiene simple-history, su tabla Historical*."""
    yield model
    history = getattr(model, 'history', None)
    if history is not None and hasattr(history, 'model'):
        yield history.model


def _names_in(model, field_name, only=None):
    queryset = (model._default_manager.exclude(**{f'{field_name}__isnull': True})
                .exclude(**{field_name: ''}))
    if only is not None:
        queryset = queryset.filter(**{f'{field_name}__in': only})
    return set(queryset.values_list(field_name, flat=True).distinct())


def referenced_names(only=None):
    """Nombres de archivo que alguna fila usa: viva o del historial (cualquier versión anterior).
    Con `only`, limita la búsqueda a esos nombres."""
    names = set()
    for model, fields in file_fields_by_model().items():
        for field in fields:
            for table in _models_with_history(model):
                names |= _names_in(table, field.name, only)
    return names


def is_referenced(name):
    return bool(referenced_names(only=[name]))


def _delete_quietly(storage, name):
    if is_referenced(name):
        return  # el historial (u otra fila) todavía lo usa: se conserva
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
