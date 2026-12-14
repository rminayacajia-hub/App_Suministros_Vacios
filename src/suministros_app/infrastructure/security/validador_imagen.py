"""Validación estricta de imágenes subidas (OWASP File Upload Cheat Sheet)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from suministros_app.domain.exceptions import ImagenInvalidaError

EXTENSIONES_PERMITIDAS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".webp"})
FORMATOS_PERMITIDOS: frozenset[str] = frozenset({"JPEG", "PNG", "WEBP"})
MAX_IMAGE_PIXELS_SEGURO: int = 40_000_000  # 40 megapíxeles (anti decompression bomb)

# Configurado a nivel de módulo para evitar mutación de estado global por petición.
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS_SEGURO


def _detectar_formato_magic_bytes(contenido: bytes) -> str | None:
    """Identifica el formato real de imagen a partir de sus magic bytes."""
    if len(contenido) < 12:
        return None
    if contenido.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if contenido.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if contenido[:4] == b"RIFF" and contenido[8:12] == b"WEBP":
        return "WEBP"
    return None


class ValidadorArchivoImagen:
    """Valida extensión, tamaño, magic bytes, límites de píxeles e integridad con Pillow."""

    def __init__(self, max_upload_bytes: int = 15 * 1024 * 1024) -> None:
        self._max_upload_bytes = max_upload_bytes

    def validar(self, contenido: bytes, nombre_archivo: str) -> str:
        """Verifica seguridad de la imagen y retorna su formato (`JPEG`/`PNG`/`WEBP`)."""
        if not nombre_archivo or not nombre_archivo.strip():
            raise ImagenInvalidaError("El nombre del archivo de imagen es obligatorio.")

        extension = Path(nombre_archivo).suffix.lower()
        if extension not in EXTENSIONES_PERMITIDAS:
            raise ImagenInvalidaError(
                f"Extensión de imagen no permitida ('{extension or 'sin extensión'}'). "
                "Formatos válidos: .jpg, .jpeg, .png, .webp."
            )

        if not contenido:
            raise ImagenInvalidaError("El archivo de imagen está vacío.")

        if len(contenido) > self._max_upload_bytes:
            limite_mb = round(self._max_upload_bytes / (1024 * 1024), 1)
            raise ImagenInvalidaError(
                f"La imagen supera el tamaño máximo permitido de {limite_mb} MB."
            )

        formato_magic = _detectar_formato_magic_bytes(contenido)
        if formato_magic is None:
            raise ImagenInvalidaError(
                "El contenido del archivo no corresponde a una imagen JPEG, PNG o WEBP válida."
            )

        try:
            with Image.open(BytesIO(contenido)) as img:
                formato_pillow = (img.format or "").upper()
                img.verify()
        except Image.DecompressionBombError as exc:
            raise ImagenInvalidaError(
                "La imagen excede el límite seguro de resolución (posible bomba de descompresión)."
            ) from exc
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise ImagenInvalidaError(
                "El archivo de imagen está corrupto o no pudo ser decodificado de forma segura."
            ) from exc

        # Fotos de celular (iPhone/Android) pueden ser JPEG Multi-Picture Object (MPO).
        if formato_pillow == "MPO" and formato_magic == "JPEG":
            formato_pillow = "JPEG"

        if formato_pillow not in FORMATOS_PERMITIDOS or formato_pillow != formato_magic:
            raise ImagenInvalidaError(
                "Inconsistencia detectada entre la cabecera binaria y el formato de la imagen."
            )

        return formato_pillow
