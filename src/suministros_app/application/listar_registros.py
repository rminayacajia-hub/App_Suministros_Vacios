"""Caso de uso: listar archivos Excel operativos y consultar el estado de la hoja SP."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from suministros_app.domain.entities import EstadoHojaSP
from suministros_app.domain.exceptions import ArchivoNoEncontradoError
from suministros_app.domain.ports import IRepositorioExcel

EXTENSIONES_EXCEL_VALIDAS: frozenset[str] = frozenset({".xlsx"})


class ListarRegistrosUseCase:
    """Lista los archivos Excel disponibles y obtiene las filas registradas en la hoja SP."""

    def __init__(
        self,
        directorio_excel: Path,
        validador_ruta: Callable[[str], Path],
        repositorio_factory: Callable[[Path], IRepositorioExcel],
    ) -> None:
        self._directorio_excel = directorio_excel
        self._validador_ruta = validador_ruta
        self._repositorio_factory = repositorio_factory

    def listar_archivos(self) -> list[str]:
        """Retorna los nombres de archivos `.xlsx` operativos presentes en la carpeta."""
        if not self._directorio_excel.is_dir():
            return []

        archivos = [
            item.name
            for item in self._directorio_excel.iterdir()
            if item.is_file()
            and item.suffix.lower() in EXTENSIONES_EXCEL_VALIDAS
            and not item.name.startswith("~$")
        ]
        return sorted(archivos, key=str.lower)

    def obtener_estado_sp(self, nombre_archivo: str) -> EstadoHojaSP:
        """Valida la ruta del archivo y retorna el estado actual de su hoja `SP`."""
        ruta_archivo = self._validador_ruta(nombre_archivo)
        if not ruta_archivo.is_file():
            raise ArchivoNoEncontradoError(
                f"No se encontró el archivo Excel '{nombre_archivo}' en la carpeta operativa."
            )

        repositorio = self._repositorio_factory(ruta_archivo)
        return repositorio.leer_estado_sp(ruta_archivo)
