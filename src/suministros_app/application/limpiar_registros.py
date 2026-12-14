"""Caso de uso: limpiar los registros de la hoja SP creando un respaldo obligatorio previo."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from suministros_app.domain.entities import EstadoHojaSP
from suministros_app.domain.exceptions import ArchivoNoEncontradoError
from suministros_app.domain.ports import IGestorRespaldos, IRepositorioExcel


class LimpiarRegistrosUseCase:
    """Respalda el archivo Excel y restaura la hoja `SP` a sus 8 filas base vacías."""

    def __init__(
        self,
        validador_ruta: Callable[[str], Path],
        gestor_respaldos: IGestorRespaldos,
        repositorio_factory: Callable[[Path], IRepositorioExcel],
    ) -> None:
        self._validador_ruta = validador_ruta
        self._gestor_respaldos = gestor_respaldos
        self._repositorio_factory = repositorio_factory

    def ejecutar(self, nombre_archivo: str) -> tuple[EstadoHojaSP, str]:
        """Valida ruta, crea respaldo previo y limpia la hoja `SP` retornando estado y respaldo."""
        ruta_archivo = self._validador_ruta(nombre_archivo)
        if not ruta_archivo.is_file():
            raise ArchivoNoEncontradoError(
                f"No se encontró el archivo Excel '{nombre_archivo}' en la carpeta operativa."
            )

        respaldo = self._gestor_respaldos.crear_respaldo(ruta_archivo)
        repositorio = self._repositorio_factory(ruta_archivo)
        estado_limpio = repositorio.limpiar_hoja_sp(ruta_archivo)
        return estado_limpio, str(respaldo.ruta)
