"""Adaptador de persistencia para archivos `.xlsx` mediante `openpyxl`."""

from __future__ import annotations

from copy import copy
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from suministros_app.domain.entities import (
    EstadoHojaSP,
    FilaRecoleccion,
    ResultadoItemLote,
    ResultadoRegistro,
    ResultadoRegistroLote,
    SolicitudRegistro,
)
from suministros_app.domain.exceptions import (
    ArchivoBloqueadoError,
    EstructuraExcelInvalidaError,
    SerialDuplicadoError,
)

NOMBRE_HOJA_SP = "SP"
FILA_INICIO_DATOS = 9
FORMATO_FECHA_HVQ = "[$-409]d-mmm-yy;@"


def _extraer_fecha(valor: Any) -> date | None:
    """Extrae un `date` desde el valor de una celda si representa una fecha."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        texto = valor.strip()
        if len(texto) >= 10:
            try:
                return date.fromisoformat(texto[:10])
            except ValueError:
                return None
    return None


def _actualizar_fecha_columna_b(ws: Worksheet, fila_destino: int, fecha_actual: date) -> None:
    """Actualiza `B{fila}` con la fecha de hoy si está vacía o difiere de `date.today()`."""
    celda_fecha = ws.cell(row=fila_destino, column=2)
    fecha_existente = _extraer_fecha(celda_fecha.value)
    if fecha_existente != fecha_actual:
        celda_fecha.value = fecha_actual
        celda_fecha.number_format = FORMATO_FECHA_HVQ


def _insertar_fila_expandida(ws: Worksheet, fila_total: int) -> tuple[int, int]:
    """Inserta una fila antes del total clonando estilos `B:K`, datos `B:G` y fórmula `=SUM`."""
    fila_destino = fila_total
    fila_anterior = fila_destino - 1

    ws.insert_rows(idx=fila_total, amount=1)
    nueva_fila_total = fila_total + 1

    for col in range(2, 12):
        _clonar_estilo_celda(
            ws.cell(row=fila_anterior, column=col),
            ws.cell(row=fila_destino, column=col),
        )
    altura_anterior = ws.row_dimensions[fila_anterior].height
    if altura_anterior is not None:
        ws.row_dimensions[fila_destino].height = altura_anterior

    for col in range(2, 8):
        ws.cell(row=fila_destino, column=col).value = ws.cell(
            row=fila_anterior, column=col
        ).value
    for col in range(8, 12):
        ws.cell(row=fila_destino, column=col).value = None

    ws.cell(row=nueva_fila_total, column=11).value = (
        f"=SUM(K{FILA_INICIO_DATOS}:K{fila_destino})"
    )
    return fila_destino, nueva_fila_total


def _escribir_datos_fila(
    ws: Worksheet,
    fila_destino: int,
    solicitud: SolicitudRegistro,
    fecha_actual: date,
) -> None:
    """Aplica regla de fecha en B y escribe `H:K` con formatos seguros."""
    _actualizar_fecha_columna_b(ws, fila_destino, fecha_actual)

    celda_serial = ws.cell(row=fila_destino, column=8)
    celda_serial.number_format = "@"
    celda_serial.value = solicitud.serial

    if solicitud.tipo_producto is not None:
        ws.cell(row=fila_destino, column=9).value = solicitud.tipo_producto.value

    if solicitud.pn is not None:
        celda_pn = ws.cell(row=fila_destino, column=10)
        celda_pn.number_format = "@"
        celda_pn.value = solicitud.pn

    ws.cell(row=fila_destino, column=11).value = int(solicitud.cantidad)


def _verificar_archivo_no_bloqueado(ruta_archivo: Path) -> None:
    """Verifica que el archivo `.xlsx` no esté bloqueado por otro proceso antes de escribir."""
    try:
        with ruta_archivo.open("r+b"):
            pass
    except OSError as exc:
        raise ArchivoBloqueadoError(
            "El archivo está abierto en Excel o bloqueado por otro proceso. "
            "Ciérralo y vuelve a intentar."
        ) from exc


def _normalizar_texto_celda(valor: Any) -> str | None:
    """Convierte el valor de una celda openpyxl en texto limpio o `None`."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m-%d")
    if isinstance(valor, date):
        return valor.strftime("%Y-%m-%d")
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    texto = str(valor).strip()
    return texto if texto else None


def _convertir_entero_opcional(valor: Any) -> int | None:
    """Convierte el valor numérico de `CANT` a entero o `None`."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, str) and valor.strip().startswith("="):
        return None
    try:
        return int(round(float(valor)))
    except (TypeError, ValueError):
        return None


def _localizar_fila_totales(ws: Worksheet) -> int:
    """Localiza dinámicamente la fila cuya columna K contiene la fórmula `=SUM(...)`."""
    limite = max(ws.max_row + 5, 50)
    for fila in range(FILA_INICIO_DATOS, limite + 1):
        valor = ws.cell(row=fila, column=11).value
        if isinstance(valor, str) and valor.strip().upper().startswith("=SUM("):
            return fila

    raise EstructuraExcelInvalidaError(
        "No se encontró la fila de totales con fórmula '=SUM(...)' en la columna K de la hoja SP."
    )


def _clonar_estilo_celda(origen: Any, destino: Any) -> None:
    """Clona fuente, bordes, relleno, formato numérico, alineación y protección de una celda."""
    if origen.has_style:
        destino.font = copy(origen.font)
        destino.border = copy(origen.border)
        destino.fill = copy(origen.fill)
        destino.number_format = origen.number_format
        destino.alignment = copy(origen.alignment)
        destino.protection = copy(origen.protection)


def _leer_filas_sp(ws: Worksheet, fila_total: int) -> tuple[list[FilaRecoleccion], int, int, int]:
    """Lee todas las filas `9..fila_total-1` de la hoja `SP` y calcula los totales."""
    filas: list[FilaRecoleccion] = []
    ocupadas = 0
    libres = 0
    suma_total = 0

    for r in range(FILA_INICIO_DATOS, fila_total):
        serial = _normalizar_texto_celda(ws.cell(row=r, column=8).value)
        cantidad = _convertir_entero_opcional(ws.cell(row=r, column=11).value)
        if serial:
            ocupadas += 1
        else:
            libres += 1
        if cantidad is not None:
            suma_total += cantidad

        filas.append(
            FilaRecoleccion(
                numero_fila=r,
                fecha=_normalizar_texto_celda(ws.cell(row=r, column=2).value),
                sp=_normalizar_texto_celda(ws.cell(row=r, column=3).value),
                contacto=_normalizar_texto_celda(ws.cell(row=r, column=4).value),
                telefono=_normalizar_texto_celda(ws.cell(row=r, column=5).value),
                direccion=_normalizar_texto_celda(ws.cell(row=r, column=6).value),
                ciudad=_normalizar_texto_celda(ws.cell(row=r, column=7).value),
                serial=serial,
                tipo_producto=_normalizar_texto_celda(ws.cell(row=r, column=9).value),
                pn=_normalizar_texto_celda(ws.cell(row=r, column=10).value),
                cantidad=cantidad,
            )
        )

    return filas, ocupadas, libres, suma_total


class AdaptadorExcelOpenpyxlXlsx:
    """Implementa `IRepositorioExcel` para archivos `.xlsx` utilizando `openpyxl`."""

    def leer_estado_sp(self, ruta_archivo: Path) -> EstadoHojaSP:
        """Lee la hoja `SP` de un archivo `.xlsx` y retorna su estado actual."""
        wb = load_workbook(filename=ruta_archivo, data_only=False)
        try:
            if NOMBRE_HOJA_SP not in wb.sheetnames:
                raise EstructuraExcelInvalidaError(
                    f"El libro Excel no contiene la hoja requerida '{NOMBRE_HOJA_SP}'."
                )
            ws = wb[NOMBRE_HOJA_SP]
            fila_total = _localizar_fila_totales(ws)
            filas, ocupadas, libres, suma_total = _leer_filas_sp(ws, fila_total)

            return EstadoHojaSP(
                archivo=ruta_archivo.name,
                filas=filas,
                filas_ocupadas=ocupadas,
                filas_libres=libres,
                fila_total=fila_total,
                suma_total=suma_total,
            )
        finally:
            wb.close()

    def registrar_suministro(
        self,
        ruta_archivo: Path,
        solicitud: SolicitudRegistro,
        ruta_respaldo: str = "",
        sha256_respaldo: str = "",
    ) -> ResultadoRegistro:
        """Registra el suministro en la primera fila libre o inserta una nueva fila en `.xlsx`."""
        _verificar_archivo_no_bloqueado(ruta_archivo)
        wb = load_workbook(filename=ruta_archivo, data_only=False)
        try:
            if NOMBRE_HOJA_SP not in wb.sheetnames:
                raise EstructuraExcelInvalidaError(
                    f"El libro Excel no contiene la hoja requerida '{NOMBRE_HOJA_SP}'."
                )
            ws = wb[NOMBRE_HOJA_SP]
            fila_total = _localizar_fila_totales(ws)

            # 1. Verificar duplicados y localizar primera fila libre.
            primera_fila_libre: int | None = None
            serial_objetivo = solicitud.serial.strip().upper()

            for r in range(FILA_INICIO_DATOS, fila_total):
                valor_h = _normalizar_texto_celda(ws.cell(row=r, column=8).value)
                if valor_h:
                    if valor_h.upper() == serial_objetivo and not solicitud.permitir_duplicado:
                        raise SerialDuplicadoError(serial_objetivo, r)
                elif primera_fila_libre is None:
                    primera_fila_libre = r

            # 2. Usar primera fila libre o insertar nueva fila antes del total.
            if primera_fila_libre is not None:
                fila_destino = primera_fila_libre
                fila_creada = False
            else:
                fila_destino, fila_total = _insertar_fila_expandida(ws, fila_total)
                fila_creada = True

            # 3. Escribir los valores sanitizados y regla de fecha en columna B.
            _escribir_datos_fila(ws, fila_destino, solicitud, date.today())

            wb.save(ruta_archivo)
            _, _, _, suma_total = _leer_filas_sp(ws, fila_total)

            return ResultadoRegistro(
                archivo=ruta_archivo.name,
                fila_escrita=fila_destino,
                fila_creada=fila_creada,
                fila_total=fila_total,
                suma_total=suma_total,
                serial=solicitud.serial,
                tipo_producto=solicitud.tipo_producto.value if solicitud.tipo_producto else None,
                pn=solicitud.pn,
                cantidad=int(solicitud.cantidad),
                ruta_respaldo=ruta_respaldo,
                sha256_respaldo=sha256_respaldo,
            )
        finally:
            wb.close()

    def registrar_lote(
        self,
        ruta_archivo: Path,
        solicitudes: list[SolicitudRegistro],
        ruta_respaldo: str = "",
        sha256_respaldo: str = "",
    ) -> ResultadoRegistroLote:
        """Registra múltiples suministros abriendo y guardando el `.xlsx` una sola vez."""
        _verificar_archivo_no_bloqueado(ruta_archivo)
        wb = load_workbook(filename=ruta_archivo, data_only=False)
        try:
            if NOMBRE_HOJA_SP not in wb.sheetnames:
                raise EstructuraExcelInvalidaError(
                    f"El libro Excel no contiene la hoja requerida '{NOMBRE_HOJA_SP}'."
                )
            ws = wb[NOMBRE_HOJA_SP]
            fila_total = _localizar_fila_totales(ws)
            fecha_hoy = date.today()

            seriales_existentes: dict[str, int] = {}
            filas_libres: list[int] = []
            for r in range(FILA_INICIO_DATOS, fila_total):
                valor_h = _normalizar_texto_celda(ws.cell(row=r, column=8).value)
                if valor_h:
                    seriales_existentes.setdefault(valor_h.upper(), r)
                else:
                    filas_libres.append(r)

            items_resultado: list[ResultadoItemLote] = []
            total_registrados = 0
            total_duplicados = 0
            filas_nuevas_creadas = 0

            for idx, solicitud in enumerate(solicitudes):
                serial_objetivo = solicitud.serial.strip().upper()
                if serial_objetivo in seriales_existentes and not solicitud.permitir_duplicado:
                    fila_dup = seriales_existentes[serial_objetivo]
                    items_resultado.append(
                        ResultadoItemLote(
                            indice=idx,
                            serial=serial_objetivo,
                            estado="duplicado",
                            fila_existente=fila_dup,
                            mensaje=f"Omitido: ya existe en la fila {fila_dup}.",
                        )
                    )
                    total_duplicados += 1
                    continue

                if filas_libres:
                    fila_destino = filas_libres.pop(0)
                    fila_creada = False
                else:
                    fila_destino, fila_total = _insertar_fila_expandida(ws, fila_total)
                    fila_creada = True
                    filas_nuevas_creadas += 1

                _escribir_datos_fila(ws, fila_destino, solicitud, fecha_hoy)
                seriales_existentes.setdefault(serial_objetivo, fila_destino)

                items_resultado.append(
                    ResultadoItemLote(
                        indice=idx,
                        serial=serial_objetivo,
                        estado="registrado",
                        fila_escrita=fila_destino,
                        fila_creada=fila_creada,
                        mensaje=(
                            f"Registrado en nueva fila {fila_destino}."
                            if fila_creada
                            else f"Registrado en fila {fila_destino}."
                        ),
                    )
                )
                total_registrados += 1

            if total_registrados > 0:
                wb.save(ruta_archivo)

            _, _, _, suma_total = _leer_filas_sp(ws, fila_total)

            return ResultadoRegistroLote(
                archivo=ruta_archivo.name,
                total_recibidos=len(solicitudes),
                total_registrados=total_registrados,
                total_duplicados=total_duplicados,
                total_errores=0,
                filas_nuevas_creadas=filas_nuevas_creadas,
                fila_total=fila_total,
                suma_total=suma_total,
                ruta_respaldo=ruta_respaldo,
                sha256_respaldo=sha256_respaldo,
                items=items_resultado,
            )
        finally:
            wb.close()

    def limpiar_hoja_sp(self, ruta_archivo: Path) -> EstadoHojaSP:
        """Limpia `H9:K16` y elimina filas adicionales restaurando la plantilla base de 8 filas."""
        _verificar_archivo_no_bloqueado(ruta_archivo)
        wb = load_workbook(filename=ruta_archivo, data_only=False)
        try:
            if NOMBRE_HOJA_SP not in wb.sheetnames:
                raise EstructuraExcelInvalidaError(
                    f"El libro Excel no contiene la hoja requerida '{NOMBRE_HOJA_SP}'."
                )
            ws = wb[NOMBRE_HOJA_SP]
            fila_total = _localizar_fila_totales(ws)

            if fila_total > 17:
                ws.delete_rows(idx=17, amount=fila_total - 17)
                fila_total = 17
                ws.cell(row=17, column=11).value = "=SUM(K9:K16)"

            for r in range(FILA_INICIO_DATOS, fila_total):
                for col in range(8, 12):
                    ws.cell(row=r, column=col).value = None

            wb.save(ruta_archivo)
            filas, ocupadas, libres, suma_total = _leer_filas_sp(ws, fila_total)

            return EstadoHojaSP(
                archivo=ruta_archivo.name,
                filas=filas,
                filas_ocupadas=ocupadas,
                filas_libres=libres,
                fila_total=fila_total,
                suma_total=suma_total,
            )
        finally:
            wb.close()
