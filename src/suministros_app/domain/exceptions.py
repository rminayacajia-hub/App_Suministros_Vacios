"""Excepciones tipadas de la capa de dominio."""

from __future__ import annotations


class DominioError(Exception):
    """Excepción base para errores controlados de reglas de negocio."""


class ArchivoNoEncontradoError(DominioError):
    """El archivo Excel solicitado no existe dentro de la carpeta operativa."""


class ArchivoBloqueadoError(DominioError):
    """El archivo Excel se encuentra abierto o bloqueado por otro proceso."""


class RutaInvalidaError(DominioError):
    """La ruta o nombre de archivo incumple las reglas contra Path Traversal."""


class ImagenInvalidaError(DominioError):
    """El archivo de imagen cargado incumple formato, tamaño o integridad."""


class SerialDuplicadoError(DominioError):
    """El número de serie ya existe en la columna SERIAL (H) de la hoja SP."""

    def __init__(self, serial: str, fila_existente: int) -> None:
        self.serial = serial
        self.fila_existente = fila_existente
        super().__init__(
            f"El serial '{serial}' ya se encuentra registrado en la fila {fila_existente}."
        )


class FormulaInyectadaError(DominioError):
    """El valor proporcionado contiene un patrón peligroso de Excel Formula Injection."""


class EstructuraExcelInvalidaError(DominioError):
    """La estructura esperada de la hoja SP (encabezados o fila de totales) no es válida."""
