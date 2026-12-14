"""Fábrica de adaptadores Excel según la extensión del archivo operativo."""

from __future__ import annotations

from pathlib import Path

from suministros_app.domain.exceptions import RutaInvalidaError
from suministros_app.domain.ports import IRepositorioExcel
from suministros_app.infrastructure.excel.adaptador_com_xls import AdaptadorExcelComXls
from suministros_app.infrastructure.excel.adaptador_openpyxl import AdaptadorExcelOpenpyxlXlsx


def crear_repositorio_excel(
    ruta_archivo: Path,
    *,
    refrescar_pivot: bool = True,
) -> IRepositorioExcel:
    """Retorna `AdaptadorExcelComXls` para `.xls` y `AdaptadorExcelOpenpyxlXlsx` para `.xlsx`."""
    extension = ruta_archivo.suffix.lower()
    if extension == ".xls":
        return AdaptadorExcelComXls(refrescar_pivot=refrescar_pivot)
    if extension == ".xlsx":
        return AdaptadorExcelOpenpyxlXlsx()

    raise RutaInvalidaError(
        f"Extensión de archivo Excel no soportada: '{extension}'. Usa .xls o .xlsx."
    )
