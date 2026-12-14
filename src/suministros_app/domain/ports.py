"""Puertos (interfaces) de la arquitectura hexagonal del dominio."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from suministros_app.domain.entities import (
    EstadoHojaSP,
    InfoRespaldo,
    ResultadoExtraccion,
    ResultadoRegistro,
    ResultadoRegistroLote,
    SolicitudRegistro,
)


@runtime_checkable
class IExtractorSuministro(Protocol):
    """Contrato para motores de extracción de seriales desde fotografías."""

    def extraer(self, contenido_imagen: bytes, nombre_archivo: str) -> ResultadoExtraccion:
        """Analiza los bytes de una fotografía y retorna los datos extraídos."""
        ...


@runtime_checkable
class IRepositorioExcel(Protocol):
    """Contrato para lectura y escritura segura sobre archivos Excel de recolección."""

    def leer_estado_sp(self, ruta_archivo: Path) -> EstadoHojaSP:
        """Lee las filas registradas y los totales actuales de la hoja `SP`."""
        ...

    def registrar_suministro(
        self,
        ruta_archivo: Path,
        solicitud: SolicitudRegistro,
        ruta_respaldo: str = "",
        sha256_respaldo: str = "",
    ) -> ResultadoRegistro:
        """Escribe un suministro en la primera fila libre o inserta una nueva fila."""
        ...

    def registrar_lote(
        self,
        ruta_archivo: Path,
        solicitudes: list[SolicitudRegistro],
        ruta_respaldo: str = "",
        sha256_respaldo: str = "",
    ) -> ResultadoRegistroLote:
        """Registra múltiples suministros abriendo y guardando el libro una sola vez."""
        ...

    def limpiar_hoja_sp(self, ruta_archivo: Path) -> EstadoHojaSP:
        """Limpia los registros `H9:K16` y restaura la plantilla base de 8 filas en la hoja `SP`."""
        ...


@runtime_checkable
class IValidadorImagen(Protocol):
    """Contrato para validación de seguridad e integridad de imágenes subidas."""

    def validar(self, contenido: bytes, nombre_archivo: str) -> str:
        """Valida extensión, tamaño, magic bytes e integridad; retorna formato normalizado."""
        ...


@runtime_checkable
class IGestorRespaldos(Protocol):
    """Contrato para creación y retención de copias de seguridad previas a escritura."""

    def crear_respaldo(self, ruta_archivo: Path) -> InfoRespaldo:
        """Genera una copia con marca de tiempo y calcula su huella SHA-256."""
        ...
