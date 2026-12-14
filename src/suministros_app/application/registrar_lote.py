"""Caso de uso: registrar un lote completo de suministros con un único respaldo previo."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from suministros_app.domain.entities import (
    ItemLoteRegistro,
    ResultadoItemLote,
    ResultadoRegistroLote,
    SolicitudRegistro,
)
from suministros_app.domain.exceptions import ArchivoNoEncontradoError, DominioError
from suministros_app.domain.ports import IGestorRespaldos, IRepositorioExcel
from suministros_app.domain.sanitizador import normalizar_pn, normalizar_serial


class RegistrarLoteUseCase:
    """Valida, sanitiza, respalda una sola vez y persiste un lote de suministros en Excel."""

    def __init__(
        self,
        validador_ruta: Callable[[str], Path],
        gestor_respaldos: IGestorRespaldos,
        repositorio_factory: Callable[[Path], IRepositorioExcel],
    ) -> None:
        self._validador_ruta = validador_ruta
        self._gestor_respaldos = gestor_respaldos
        self._repositorio_factory = repositorio_factory

    def ejecutar(
        self,
        nombre_archivo: str,
        items: list[ItemLoteRegistro],
        *,
        permitir_duplicados: bool = False,
    ) -> ResultadoRegistroLote:
        """Procesa un lote de registros garantizando sanitización OWASP y un solo respaldo."""
        if not items:
            raise DominioError("El lote debe contener al menos un suministro para registrar.")

        ruta_archivo = self._validador_ruta(nombre_archivo)
        if not ruta_archivo.is_file():
            raise ArchivoNoEncontradoError(
                f"No se encontró el archivo Excel '{nombre_archivo}' en la carpeta operativa."
            )

        solicitudes_validas: list[tuple[int, SolicitudRegistro]] = []
        errores_validacion: dict[int, ResultadoItemLote] = {}

        for idx, item in enumerate(items):
            try:
                cantidad = item.cantidad if item.cantidad is not None else 1
                if cantidad < 1:
                    raise DominioError("La cantidad debe ser mayor o igual a 1.")
                serial_limpio = normalizar_serial(item.serial)
                pn_limpio = normalizar_pn(item.pn)
                solicitudes_validas.append(
                    (
                        idx,
                        SolicitudRegistro(
                            archivo=ruta_archivo.name,
                            serial=serial_limpio,
                            tipo_producto=item.tipo_producto,
                            pn=pn_limpio,
                            cantidad=cantidad,
                            permitir_duplicado=permitir_duplicados or item.permitir_duplicado,
                        ),
                    )
                )
            except DominioError as exc:
                errores_validacion[idx] = ResultadoItemLote(
                    indice=idx,
                    serial=(item.serial or "").strip(),
                    estado="error",
                    mensaje=str(exc),
                )

        if not solicitudes_validas:
            items_finales = [errores_validacion[i] for i in range(len(items))]
            return ResultadoRegistroLote(
                archivo=ruta_archivo.name,
                total_recibidos=len(items),
                total_registrados=0,
                total_duplicados=0,
                total_errores=len(errores_validacion),
                filas_nuevas_creadas=0,
                fila_total=0,
                suma_total=0,
                ruta_respaldo="",
                sha256_respaldo="",
                items=items_finales,
            )

        # Un único respaldo previo para todo el lote (RF-09).
        respaldo = self._gestor_respaldos.crear_respaldo(ruta_archivo)
        repositorio = self._repositorio_factory(ruta_archivo)

        resultado_repo = repositorio.registrar_lote(
            ruta_archivo=ruta_archivo,
            solicitudes=[sol for _, sol in solicitudes_validas],
            ruta_respaldo=str(respaldo.ruta),
            sha256_respaldo=respaldo.sha256,
        )

        # Reconstruir la lista de resultados conservando los índices originales del lote.
        resultados_por_indice: dict[int, ResultadoItemLote] = dict(errores_validacion)
        for pos_valida, item_repo in enumerate(resultado_repo.items):
            indice_original = solicitudes_validas[pos_valida][0]
            resultados_por_indice[indice_original] = ResultadoItemLote(
                indice=indice_original,
                serial=item_repo.serial,
                estado=item_repo.estado,
                fila_escrita=item_repo.fila_escrita,
                fila_creada=item_repo.fila_creada,
                mensaje=item_repo.mensaje,
                fila_existente=item_repo.fila_existente,
            )

        items_ordenados = [resultados_por_indice[i] for i in range(len(items))]
        return ResultadoRegistroLote(
            archivo=resultado_repo.archivo,
            total_recibidos=len(items),
            total_registrados=resultado_repo.total_registrados,
            total_duplicados=resultado_repo.total_duplicados,
            total_errores=resultado_repo.total_errores + len(errores_validacion),
            filas_nuevas_creadas=resultado_repo.filas_nuevas_creadas,
            fila_total=resultado_repo.fila_total,
            suma_total=resultado_repo.suma_total,
            ruta_respaldo=resultado_repo.ruta_respaldo,
            sha256_respaldo=resultado_repo.sha256_respaldo,
            items=items_ordenados,
        )
