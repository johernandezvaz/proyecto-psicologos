import logging

from whitenoise.storage import CompressedManifestStaticFilesStorage

logger = logging.getLogger(__name__)


class TolerantStaticFilesStorage(CompressedManifestStaticFilesStorage):
    """Estáticos comprimidos y versionados (hash en el nombre) para WhiteNoise.

    Si una plantilla pide un archivo que no existe, devuelve la URL sin hash
    (esa imagen da 404) y deja un aviso en el log, en vez de tumbar toda la
    página con un error 500. Hay referencias rotas conocidas (T15 del análisis).
    """

    def url(self, name, force=False):
        try:
            return super().url(name, force)
        except ValueError:
            logger.warning('Estático inexistente referenciado: %s', name)
            return f'{self.base_url}{name}'
