"""Limpieza de imágenes subidas antes de guardarlas (T17).

Las fotos de celular traen EXIF con la ubicación GPS, el modelo del teléfono y la fecha: datos
que no deben acompañar a una foto clínica. Toda imagen nueva se abre con Pillow, se gira según
su orientación, se limita a MAX_SIDE px por lado y se vuelve a codificar sin metadatos.
"""
import io

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import InMemoryUploadedFile, UploadedFile
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_SIDE = 2048
# Una imagen muy grande en píxeles pero ligera en bytes podría agotar la memoria al decodificarse.
MAX_PIXELS = 50_000_000
JPEG_QUALITY = 85
ALLOWED_FORMATS = {'JPEG', 'PNG', 'WEBP'}
INVALID = 'El archivo no es una imagen válida. Usa una foto JPG, PNG o WebP.'


def sanitize_image(upload):
    """Devuelve una copia limpia de `upload`, o `upload` tal cual si no es un archivo nuevo."""
    if not isinstance(upload, UploadedFile):
        return upload  # la imagen ya guardada (FieldFile) no se toca

    try:
        upload.seek(0)
        with Image.open(upload) as original:
            if original.format not in ALLOWED_FORMATS:
                raise ValidationError(INVALID)
            if original.width * original.height > MAX_PIXELS:
                raise ValidationError('La imagen tiene demasiados píxeles. Usa una de menor resolución.')
            original.load()
            image = ImageOps.exif_transpose(original)  # aplica la orientación antes de quitar el EXIF
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as exc:
        raise ValidationError(INVALID) from exc

    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)  # solo reduce, nunca agranda

    icc_profile = image.info.get('icc_profile')  # perfil de color: no identifica a nadie
    image.info.clear()  # fuera EXIF (con GPS), XMP, comentarios y texto PNG

    has_alpha = image.mode in ('RGBA', 'LA') or (image.mode == 'P' and 'transparency' in image.info)
    buffer = io.BytesIO()
    options = {'icc_profile': icc_profile} if icc_profile else {}
    if has_alpha:
        image.save(buffer, 'PNG', optimize=True, **options)
        name, content_type = 'imagen.png', 'image/png'
    else:
        image.convert('RGB').save(buffer, 'JPEG', quality=JPEG_QUALITY, optimize=True, **options)
        name, content_type = 'imagen.jpg', 'image/jpeg'

    size = buffer.tell()
    buffer.seek(0)
    # Nombre genérico: el original (que podría llevar el nombre del paciente) se descarta.
    return InMemoryUploadedFile(buffer, getattr(upload, 'field_name', None), name, content_type, size, None)
