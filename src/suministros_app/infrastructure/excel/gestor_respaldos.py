"""Gestor automático de copias de seguridad con huella SHA-256 y política de retención."""

from __future__ import annotations

import hashlib
import shutil
from datetime import datetime
from pathlib import Path

from suministros_app.domain.entities import InfoRespaldo
from suministros_app.domain.exceptions import ArchivoNoEncontradoError


def _calcular_sha256(ruta: Path) -> str:
    """Calcula el hash SHA-256 de un archivo leyendo por bloques."""
    digest = hashlib.sha256()
    with ruta.open("rb") as fh:
        for bloque in iter(lambda: fh.read(65536), b""):
            digest.update(bloque)
    return digest.hexdigest()


class GestorRespaldosExcel:
    """Crea respaldos con marca de tiempo en `_respaldos/` y aplica retención máxima."""

    def __init__(self, max_backup_count: int = 30, nombre_subcarpeta: str = "_respaldos") -> None:
        self._max_backup_count = max(1, max_backup_count)
        self._nombre_subcarpeta = nombre_subcarpeta

    def crear_respaldo(self, ruta_archivo: Path) -> InfoRespaldo:
        """Copia el archivo Excel original antes de modificarlo y purga respaldos antiguos."""
        if not ruta_archivo.is_file():
            raise ArchivoNoEncontradoError(
                f"No se puede respaldar el archivo porque no existe: '{ruta_archivo.name}'."
            )

        carpeta_respaldos = ruta_archivo.parent / self._nombre_subcarpeta
        carpeta_respaldos.mkdir(parents=True, exist_ok=True)

        marca_tiempo = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        nombre_respaldo = f"{ruta_archivo.stem}_{marca_tiempo}{ruta_archivo.suffix}"
        ruta_destino = carpeta_respaldos / nombre_respaldo

        shutil.copy2(ruta_archivo, ruta_destino)
        sha256 = _calcular_sha256(ruta_destino)

        self._aplicar_retencion(carpeta_respaldos, ruta_archivo.stem, ruta_archivo.suffix)

        return InfoRespaldo(ruta=ruta_destino, sha256=sha256)

    def _aplicar_retencion(
        self,
        carpeta_respaldos: Path,
        prefijo_stem: str,
        extension: str,
    ) -> None:
        """Mantiene únicamente los `max_backup_count` respaldos más recientes por archivo."""
        patron = f"{prefijo_stem}_*{extension}"
        respaldos = [p for p in carpeta_respaldos.glob(patron) if p.is_file()]
        respaldos.sort(key=lambda p: p.stat().st_mtime, reverse=True)

        for antiguo in respaldos[self._max_backup_count :]:
            try:
                antiguo.unlink()
            except OSError:
                continue
