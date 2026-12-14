"""Caso de uso: registrar un suministro validado en la hoja SP del Excel."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from suministros_app.domain.entities import ResultadoRegistro, SolicitudRegistro
from suministros_app.domain.exceptions import ArchivoNoEncontradoError, DominioError
from suministros_app.domain.ports import IGestorRespaldos, IRepositorioExcel
from suministros_app.domain.sanitizador import normalizar_pn, normalizar_serial


class RegistrarSuministroUseCase:
    """Sanitiza datos, crea respaldo automático y persiste el suministro en Excel."""

    def __init__(
        self,
        validador_ruta: Callable[[str], Path],
        gestor_respaldos: IGestorRespaldos,
        repositorio_factory: Callable[[Path], IRepositorioExcel],
    ) -> None:
        self._validador_ruta = validador_ruta
        self._gestor_respaldos = gestor_respaldos
        self._repositorio_factory = repositorio_factory

    def ejecutar(self, solicitud: SolicitudRegistro) -> ResultadoRegistro:
        """Ejecuta el flujo completo de registro seguro en Excel."""
        if solicitud.cantidad < 1:
            raise DominioError("La cantidad debe ser un número entero mayor o igual a 1.")

        serial_limpio = normalizar_serial(solicitud.serial)
        pn_limpio = normalizar_pn(solicitud.pn)

        ruta_archivo = self._validador_ruta(solicitud.archivo)
        if not ruta_archivo.is_file():
            raise ArchivoNoEncontradoError(
                f"No se encontró el archivo Excel '{solicitud.archivo}' en la carpeta operativa."
            )

        solicitud_sanitizada = SolicitudRegistro(
            archivo=ruta_archivo.name,
            serial=serial_limpio,
            tipo_producto=solicitud.tipo_producto,
            pn=pn_limpio,
            cantidad=solicitud.cantidad,
            permitir_duplicado=solicitud.permitir_duplicado,
        )

        # Crear respaldo antes de cualquier escritura (RF-09).
        respaldo = self._gestor_respaldos.crear_respaldo(ruta_archivo)

        repositorio = self._repositorio_factory(ruta_archivo)
        return repositorio.registrar_suministro(
            ruta_archivo=ruta_archivo,
            solicitud=solicitud_sanitizada,
            ruta_respaldo=str(respaldo.ruta),
            sha256_respaldo=respaldo.sha256,
        )
