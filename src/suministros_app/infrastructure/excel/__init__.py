"""Adaptadores de persistencia en Excel (.xls COM y .xlsx openpyxl) y respaldos."""

from suministros_app.infrastructure.excel.adaptador_com_xls import AdaptadorExcelComXls
from suministros_app.infrastructure.excel.adaptador_openpyxl import AdaptadorExcelOpenpyxlXlsx
from suministros_app.infrastructure.excel.factory import crear_repositorio_excel
from suministros_app.infrastructure.excel.generador_plantilla import (
    asegurar_archivo_hoy,
    nombre_archivo_hoy,
)
from suministros_app.infrastructure.excel.gestor_respaldos import GestorRespaldosExcel

__all__ = [
    "AdaptadorExcelComXls",
    "AdaptadorExcelOpenpyxlXlsx",
    "GestorRespaldosExcel",
    "asegurar_archivo_hoy",
    "crear_repositorio_excel",
    "nombre_archivo_hoy",
]
