"""Adaptador de persistencia para archivos `.xls` (BIFF8) mediante Microsoft Excel COM."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any, TypeVar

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
    DominioError,
    EstructuraExcelInvalidaError,
    SerialDuplicadoError,
)

logger = logging.getLogger(__name__)

NOMBRE_HOJA_SP = "SP"
NOMBRE_HOJA_PIVOT = "Hoja1"
FILA_INICIO_DATOS = 9
XL_DOWN = -4121
XL_UP = -4162
XL_PASTE_FORMATS = -4122
MSO_AUTOMATION_SECURITY_FORCE_DISABLE = 3
FORMATO_FECHA_HVQ = "[$-409]d-mmm-yy;@"

# Códigos HRESULT COM temporales cuando Excel está ocupado o rechaza llamadas RPC.
CODIGOS_COM_REINTENTABLES: frozenset[int] = frozenset({-2147418111, -2147417846})
MENSAJE_COM_RECHAZADO = (
    "Microsoft Excel rechazó la operación temporalmente; verifica que el archivo no esté "
    "en edición o con un cuadro de diálogo abierto e intenta de nuevo."
)
MENSAJE_COM_NO_GUARDADO = (
    "Microsoft Excel no permitió guardar los cambios "
    "(verifica la activación de Office o usa formato .xlsx)."
)

T = TypeVar("T")


def _obtener_codigo_com(exc: Exception) -> int | None:
    """Extrae el código HRESULT entero de una excepción COM si existe."""
    hresult = getattr(exc, "hresult", None)
    if isinstance(hresult, int):
        return hresult
    if exc.args and isinstance(exc.args[0], int):
        return exc.args[0]
    return None


def _es_error_com_reintentable(exc: Exception) -> bool:
    """Indica si una excepción corresponde a RPC_E_CALL_REJECTED o RPC_E_SERVERCALL_RETRYLATER."""
    codigo = _obtener_codigo_com(exc)
    return codigo in CODIGOS_COM_REINTENTABLES


def _es_error_com(exc: Exception) -> bool:
    """Determina si la excepción proviene de la capa COM (`pywintypes.com_error`)."""
    if exc.__class__.__name__ == "com_error":
        return True
    codigo = _obtener_codigo_com(exc)
    return codigo is not None and codigo < 0


def _ejecutar_com_con_reintento(
    fn: Callable[[], T],
    *,
    intentos: int = 15,
    espera: float = 0.25,
) -> T:
    """Ejecuta una operación COM reintentando ante rechazos temporales de Excel."""
    ultimo_error: Exception | None = None
    for intento in range(1, intentos + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            if not _es_error_com_reintentable(exc):
                raise
            ultimo_error = exc
            if intento < intentos:
                time.sleep(espera)

    raise ArchivoBloqueadoError(MENSAJE_COM_RECHAZADO) from ultimo_error


def _verificar_archivo_no_bloqueado(ruta_archivo: Path) -> None:
    """Comprueba si el archivo puede abrirse para escritura antes de invocar Excel COM."""
    try:
        with ruta_archivo.open("r+b"):
            pass
    except OSError as exc:
        raise ArchivoBloqueadoError(
            "El archivo está abierto en Excel o bloqueado por otro proceso. "
            "Ciérralo y vuelve a intentar."
        ) from exc


def _verificar_guardado_com(wb: Any, ruta_archivo: Path) -> None:
    """Confirma que Excel COM efectivamente guardó el libro y evita falsos positivos."""
    saved = _ejecutar_com_con_reintento(lambda: getattr(wb, "Saved", True))
    if saved is False or not ruta_archivo.is_file():
        raise ArchivoBloqueadoError(MENSAJE_COM_NO_GUARDADO)


def _normalizar_texto_celda(valor: Any) -> str | None:
    """Convierte el valor COM de una celda en texto legible o `None` si está vacía."""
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
    """Convierte el valor numérico de `CANT` a entero o `None` si está vacío."""
    if valor is None or valor == "":
        return None
    try:
        return int(round(float(valor)))
    except (TypeError, ValueError):
        return None


def _extraer_fecha(valor: Any) -> date | None:
    """Extrae un `date` desde el valor de una celda COM si representa una fecha."""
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


def _actualizar_fecha_columna_b_com(ws: Any, fila_destino: int, fecha_actual: date) -> None:
    """Actualiza `B{fila}` con `date.today()` si está vacía o tiene otra fecha."""
    valor_actual = _ejecutar_com_con_reintento(lambda: ws.Cells(fila_destino, 2).Value)
    if _extraer_fecha(valor_actual) != fecha_actual:
        valor_dt = datetime(fecha_actual.year, fecha_actual.month, fecha_actual.day)
        _ejecutar_com_con_reintento(
            lambda: setattr(ws.Cells(fila_destino, 2), "Value", valor_dt)
        )
        _ejecutar_com_con_reintento(
            lambda: setattr(ws.Cells(fila_destino, 2), "NumberFormat", FORMATO_FECHA_HVQ)
        )


def _insertar_fila_expandida_com(excel: Any, ws: Any, fila_total: int) -> tuple[int, int]:
    """Inserta una fila antes del total clonando estilos `B:K`, datos `B:G` y fórmula `=SUM`."""
    fila_destino = fila_total
    fila_anterior = fila_destino - 1

    _ejecutar_com_con_reintento(lambda: ws.Rows(fila_total).Insert(Shift=XL_DOWN))
    nueva_fila_total = fila_total + 1

    rango_origen = _ejecutar_com_con_reintento(
        lambda: ws.Range(f"B{fila_anterior}:K{fila_anterior}")
    )
    rango_destino = _ejecutar_com_con_reintento(
        lambda: ws.Range(f"B{fila_destino}:K{fila_destino}")
    )
    _ejecutar_com_con_reintento(rango_origen.Copy)
    _ejecutar_com_con_reintento(lambda: rango_destino.PasteSpecial(Paste=XL_PASTE_FORMATS))
    excel.CutCopyMode = False

    altura = _ejecutar_com_con_reintento(lambda: ws.Rows(fila_anterior).RowHeight)
    _ejecutar_com_con_reintento(lambda: setattr(ws.Rows(fila_destino), "RowHeight", altura))

    for col in range(2, 8):
        valor_base = _ejecutar_com_con_reintento(lambda c=col: ws.Cells(fila_anterior, c).Value)
        _ejecutar_com_con_reintento(
            lambda c=col, v=valor_base: setattr(ws.Cells(fila_destino, c), "Value", v)
        )
    for col in range(8, 12):
        _ejecutar_com_con_reintento(lambda c=col: setattr(ws.Cells(fila_destino, c), "Value", None))

    nueva_formula = f"=SUM(K{FILA_INICIO_DATOS}:K{fila_destino})"
    _ejecutar_com_con_reintento(
        lambda: setattr(ws.Cells(nueva_fila_total, 11), "Formula", nueva_formula)
    )
    return fila_destino, nueva_fila_total


def _escribir_datos_fila_com(
    ws: Any,
    fila_destino: int,
    solicitud: SolicitudRegistro,
    fecha_actual: date,
) -> None:
    """Aplica regla de fecha en B y escribe `H:K` con formatos seguros en Excel COM."""
    _actualizar_fecha_columna_b_com(ws, fila_destino, fecha_actual)

    _ejecutar_com_con_reintento(lambda: setattr(ws.Cells(fila_destino, 8), "NumberFormat", "@"))
    _ejecutar_com_con_reintento(
        lambda: setattr(ws.Cells(fila_destino, 8), "Value", solicitud.serial)
    )

    if solicitud.tipo_producto is not None:
        valor_tipo = solicitud.tipo_producto.value
        _ejecutar_com_con_reintento(
            lambda: setattr(ws.Cells(fila_destino, 9), "Value", valor_tipo)
        )

    if solicitud.pn is not None:
        _ejecutar_com_con_reintento(
            lambda: setattr(ws.Cells(fila_destino, 10), "NumberFormat", "@")
        )
        _ejecutar_com_con_reintento(
            lambda: setattr(ws.Cells(fila_destino, 10), "Value", solicitud.pn)
        )

    _ejecutar_com_con_reintento(
        lambda: setattr(ws.Cells(fila_destino, 11), "Value", int(solicitud.cantidad))
    )


def _abrir_libro_com(excel: Any, ruta_archivo: Path, *, solo_lectura: bool) -> Any:
    """Abre un libro en Excel COM con reintentos e ignorando aviso de solo lectura recomendado."""
    ruta_str = str(ruta_archivo.resolve())

    def _abrir() -> Any:
        try:
            return excel.Workbooks.Open(
                ruta_str,
                UpdateLinks=0,
                ReadOnly=solo_lectura,
                IgnoreReadOnlyRecommended=True,
            )
        except TypeError:
            return excel.Workbooks.Open(
                ruta_str,
                UpdateLinks=0,
                ReadOnly=solo_lectura,
            )

    return _ejecutar_com_con_reintento(_abrir)


def _localizar_fila_totales(ws: Any) -> int:
    """Busca dinámicamente la fila de totales cuya celda en columna K inicia con `=SUM(`."""
    filas_usadas = _ejecutar_com_con_reintento(lambda: int(ws.UsedRange.Rows.Count))
    limite_filas = max(filas_usadas + 25, 250)

    # Lectura en bloque por rango (una sola llamada COM) con fallback a `.Cells` para mocks.
    try:
        bloque_formulas = _ejecutar_com_con_reintento(
            lambda: ws.Range(f"K{FILA_INICIO_DATOS}:K{limite_filas}").Formula
        )
    except Exception:  # noqa: BLE001
        bloque_formulas = None

    if isinstance(bloque_formulas, tuple) and bloque_formulas:
        for offset, fila_tupla in enumerate(bloque_formulas):
            formula = fila_tupla[0] if isinstance(fila_tupla, tuple) else fila_tupla
            if isinstance(formula, str) and formula.strip().upper().startswith("=SUM("):
                return FILA_INICIO_DATOS + offset

    for fila in range(FILA_INICIO_DATOS, limite_filas + 1):
        formula = _ejecutar_com_con_reintento(lambda f=fila: ws.Cells(f, 11).Formula)
        if isinstance(formula, str) and formula.strip().upper().startswith("=SUM("):
            return fila

    raise EstructuraExcelInvalidaError(
        "No se encontró la fila de totales con fórmula '=SUM(...)' en la columna K de la hoja SP."
    )


def _leer_filas_sp(ws: Any, fila_total: int) -> tuple[list[FilaRecoleccion], int, int, int]:
    """Extrae las filas de datos `9..fila_total-1`, conteos y suma acumulada."""
    filas: list[FilaRecoleccion] = []
    ocupadas = 0
    libres = 0
    suma_calculada = 0

    cantidad_filas = max(0, fila_total - FILA_INICIO_DATOS)
    matriz_valores: Any = None
    if cantidad_filas > 0:
        try:
            matriz_valores = _ejecutar_com_con_reintento(
                lambda: ws.Range(f"B{FILA_INICIO_DATOS}:K{fila_total - 1}").Value
            )
        except Exception:  # noqa: BLE001
            matriz_valores = None

    # Normalizar si solo había 1 fila (Excel puede devolver una tupla de 10 o tupla de tuplas).
    usar_bloque = (
        isinstance(matriz_valores, tuple)
        and len(matriz_valores) == cantidad_filas
        and all(
            isinstance(fila_vals, tuple) and len(fila_vals) >= 10
            for fila_vals in matriz_valores
        )
    )

    if usar_bloque:
        for idx, valores in enumerate(matriz_valores):
            r = FILA_INICIO_DATOS + idx
            serial = _normalizar_texto_celda(valores[6])
            cantidad = _convertir_entero_opcional(valores[9])
            if serial:
                ocupadas += 1
            else:
                libres += 1
            if cantidad is not None:
                suma_calculada += cantidad

            filas.append(
                FilaRecoleccion(
                    numero_fila=r,
                    fecha=_normalizar_texto_celda(valores[0]),
                    sp=_normalizar_texto_celda(valores[1]),
                    contacto=_normalizar_texto_celda(valores[2]),
                    telefono=_normalizar_texto_celda(valores[3]),
                    direccion=_normalizar_texto_celda(valores[4]),
                    ciudad=_normalizar_texto_celda(valores[5]),
                    serial=serial,
                    tipo_producto=_normalizar_texto_celda(valores[7]),
                    pn=_normalizar_texto_celda(valores[8]),
                    cantidad=cantidad,
                )
            )
    else:
        for r in range(FILA_INICIO_DATOS, fila_total):
            serial = _normalizar_texto_celda(
                _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 8).Value)
            )
            cantidad = _convertir_entero_opcional(
                _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 11).Value)
            )
            if serial:
                ocupadas += 1
            else:
                libres += 1
            if cantidad is not None:
                suma_calculada += cantidad

            filas.append(
                FilaRecoleccion(
                    numero_fila=r,
                    fecha=_normalizar_texto_celda(
                        _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 2).Value)
                    ),
                    sp=_normalizar_texto_celda(
                        _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 3).Value)
                    ),
                    contacto=_normalizar_texto_celda(
                        _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 4).Value)
                    ),
                    telefono=_normalizar_texto_celda(
                        _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 5).Value)
                    ),
                    direccion=_normalizar_texto_celda(
                        _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 6).Value)
                    ),
                    ciudad=_normalizar_texto_celda(
                        _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 7).Value)
                    ),
                    serial=serial,
                    tipo_producto=_normalizar_texto_celda(
                        _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 9).Value)
                    ),
                    pn=_normalizar_texto_celda(
                        _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 10).Value)
                    ),
                    cantidad=cantidad,
                )
            )

    valor_total_celda = _convertir_entero_opcional(
        _ejecutar_com_con_reintento(lambda: ws.Cells(fila_total, 11).Value)
    )
    suma_total = valor_total_celda if valor_total_celda is not None else suma_calculada
    return filas, ocupadas, libres, suma_total


class AdaptadorExcelComXls:
    """Implementa `IRepositorioExcel` para `.xls` BIFF8 usando `pywin32` (Excel COM)."""

    def __init__(self, refrescar_pivot: bool = True) -> None:
        self._refrescar_pivot = refrescar_pivot

    def _importar_com(self) -> tuple[Any, Any]:
        """Importa `pythoncom` y `win32com.client` validando disponibilidad en Windows."""
        try:
            import pythoncom
            import win32com.client
        except ImportError as exc:
            raise DominioError(
                "pywin32 no está instalado en este entorno; es requerido para archivos .xls."
            ) from exc
        return pythoncom, win32com.client

    def _configurar_instancia_excel(self, excel: Any) -> None:
        """Aplica configuración silenciosa y segura a la instancia aislada de Excel COM."""
        excel.Visible = False
        excel.DisplayAlerts = False
        excel.ScreenUpdating = False
        try:
            excel.AutomationSecurity = MSO_AUTOMATION_SECURITY_FORCE_DISABLE
        except Exception:  # noqa: BLE001
            pass

    def _obtener_hoja_sp(self, wb: Any) -> Any:
        """Retorna la hoja `SP` del libro o lanza `EstructuraExcelInvalidaError`."""
        try:
            return _ejecutar_com_con_reintento(lambda: wb.Worksheets(NOMBRE_HOJA_SP))
        except DominioError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise EstructuraExcelInvalidaError(
                f"El libro Excel no contiene la hoja requerida '{NOMBRE_HOJA_SP}'."
            ) from exc

    def _refrescar_tablas_dinamicas(self, wb: Any) -> None:
        """Refresca las Tablas Dinámicas de `Hoja1` si está habilitado en configuración."""
        if not self._refrescar_pivot:
            return
        try:
            hoja_pivot = _ejecutar_com_con_reintento(lambda: wb.Worksheets(NOMBRE_HOJA_PIVOT))
            tablas = _ejecutar_com_con_reintento(hoja_pivot.PivotTables)
            if tablas.Count > 0:
                for idx in range(1, tablas.Count + 1):
                    _ejecutar_com_con_reintento(lambda i=idx: tablas.Item(i).RefreshTable())
                _ejecutar_com_con_reintento(wb.RefreshAll)
        except Exception as exc:  # noqa: BLE001
            logger.warning("No se pudo refrescar la Tabla Dinámica en Hoja1: %s", exc)

    def leer_estado_sp(self, ruta_archivo: Path) -> EstadoHojaSP:
        """Lee la hoja `SP` de un archivo `.xls` en modo solo lectura vía Excel COM."""
        pythoncom, win32_client = self._importar_com()
        pythoncom.CoInitialize()
        excel = None
        wb = None
        try:
            excel = win32_client.DispatchEx("Excel.Application")
            self._configurar_instancia_excel(excel)

            wb = _abrir_libro_com(excel, ruta_archivo, solo_lectura=True)
            ws = self._obtener_hoja_sp(wb)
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
        except DominioError:
            raise
        except Exception as exc:
            if _es_error_com(exc):
                raise ArchivoBloqueadoError(MENSAJE_COM_RECHAZADO) from exc
            raise
        finally:
            if wb is not None:
                try:
                    wb.Close(SaveChanges=False)
                except Exception:  # noqa: BLE001
                    pass
            if excel is not None:
                try:
                    excel.Quit()
                except Exception:  # noqa: BLE001
                    pass
            pythoncom.CoUninitialize()

    def registrar_suministro(
        self,
        ruta_archivo: Path,
        solicitud: SolicitudRegistro,
        ruta_respaldo: str = "",
        sha256_respaldo: str = "",
    ) -> ResultadoRegistro:
        """Escribe el suministro en la primera fila libre o inserta una nueva fila en `.xls`."""
        _verificar_archivo_no_bloqueado(ruta_archivo)
        pythoncom, win32_client = self._importar_com()
        pythoncom.CoInitialize()
        excel = None
        wb = None
        guardado = False

        try:
            excel = win32_client.DispatchEx("Excel.Application")
            self._configurar_instancia_excel(excel)

            wb = _abrir_libro_com(excel, ruta_archivo, solo_lectura=False)
            ws = self._obtener_hoja_sp(wb)
            fila_total = _localizar_fila_totales(ws)

            # 1. Verificar duplicados y localizar primera fila libre en H9:H{fila_total-1}.
            primera_fila_libre: int | None = None
            serial_objetivo = solicitud.serial.strip().upper()

            for r in range(FILA_INICIO_DATOS, fila_total):
                valor_h = _normalizar_texto_celda(
                    _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 8).Value)
                )
                if valor_h:
                    if valor_h.upper() == serial_objetivo and not solicitud.permitir_duplicado:
                        raise SerialDuplicadoError(serial_objetivo, r)
                elif primera_fila_libre is None:
                    primera_fila_libre = r

            # 2. Usar primera fila libre o expandir tabla insertando antes de la fila de totales.
            if primera_fila_libre is not None:
                fila_destino = primera_fila_libre
                fila_creada = False
            else:
                fila_destino, fila_total = _insertar_fila_expandida_com(excel, ws, fila_total)
                fila_creada = True

            # 3. Escribir datos sanitizados y aplicar regla de fecha en columna B.
            _escribir_datos_fila_com(ws, fila_destino, solicitud, date.today())

            # 4. Refrescar Tabla Dinámica opcionalmente y guardar.
            self._refrescar_tablas_dinamicas(wb)
            _ejecutar_com_con_reintento(wb.Save)
            _verificar_guardado_com(wb, ruta_archivo)
            guardado = True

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
        except DominioError:
            raise
        except Exception as exc:
            if _es_error_com(exc):
                raise ArchivoBloqueadoError(MENSAJE_COM_RECHAZADO) from exc
            raise
        finally:
            if wb is not None:
                try:
                    wb.Close(SaveChanges=False if not guardado else True)
                except Exception:  # noqa: BLE001
                    pass
            if excel is not None:
                try:
                    excel.Quit()
                except Exception:  # noqa: BLE001
                    pass
            pythoncom.CoUninitialize()

    def registrar_lote(
        self,
        ruta_archivo: Path,
        solicitudes: list[SolicitudRegistro],
        ruta_respaldo: str = "",
        sha256_respaldo: str = "",
    ) -> ResultadoRegistroLote:
        """Registra múltiples suministros abriendo y guardando el `.xls` una sola vez."""
        _verificar_archivo_no_bloqueado(ruta_archivo)
        pythoncom, win32_client = self._importar_com()
        pythoncom.CoInitialize()
        excel = None
        wb = None
        guardado = False

        try:
            excel = win32_client.DispatchEx("Excel.Application")
            self._configurar_instancia_excel(excel)

            wb = _abrir_libro_com(excel, ruta_archivo, solo_lectura=False)
            ws = self._obtener_hoja_sp(wb)
            fila_total = _localizar_fila_totales(ws)
            fecha_hoy = date.today()

            seriales_existentes: dict[str, int] = {}
            filas_libres: list[int] = []
            for r in range(FILA_INICIO_DATOS, fila_total):
                valor_h = _normalizar_texto_celda(
                    _ejecutar_com_con_reintento(lambda fila=r: ws.Cells(fila, 8).Value)
                )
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
                    fila_destino, fila_total = _insertar_fila_expandida_com(excel, ws, fila_total)
                    fila_creada = True
                    filas_nuevas_creadas += 1

                _escribir_datos_fila_com(ws, fila_destino, solicitud, fecha_hoy)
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
                self._refrescar_tablas_dinamicas(wb)
                _ejecutar_com_con_reintento(wb.Save)
                _verificar_guardado_com(wb, ruta_archivo)
                guardado = True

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
        except DominioError:
            raise
        except Exception as exc:
            if _es_error_com(exc):
                raise ArchivoBloqueadoError(MENSAJE_COM_RECHAZADO) from exc
            raise
        finally:
            if wb is not None:
                try:
                    wb.Close(SaveChanges=False if not guardado else True)
                except Exception:  # noqa: BLE001
                    pass
            if excel is not None:
                try:
                    excel.Quit()
                except Exception:  # noqa: BLE001
                    pass
            pythoncom.CoUninitialize()

    def limpiar_hoja_sp(self, ruta_archivo: Path) -> EstadoHojaSP:
        """Limpia `H9:K16` y restaura la plantilla base de 8 filas en `.xls` vía Excel COM."""
        _verificar_archivo_no_bloqueado(ruta_archivo)
        pythoncom, win32_client = self._importar_com()
        pythoncom.CoInitialize()
        excel = None
        wb = None
        guardado = False

        try:
            excel = win32_client.DispatchEx("Excel.Application")
            self._configurar_instancia_excel(excel)

            wb = _abrir_libro_com(excel, ruta_archivo, solo_lectura=False)
            ws = self._obtener_hoja_sp(wb)
            fila_total = _localizar_fila_totales(ws)

            if fila_total > 17:
                rango_extra = f"17:{fila_total - 1}"
                _ejecutar_com_con_reintento(lambda: ws.Rows(rango_extra).Delete(Shift=XL_UP))
                fila_total = 17
                _ejecutar_com_con_reintento(
                    lambda: setattr(ws.Cells(17, 11), "Formula", "=SUM(K9:K16)")
                )

            for r in range(FILA_INICIO_DATOS, fila_total):
                for col in range(8, 12):
                    _ejecutar_com_con_reintento(
                        lambda fila=r, c=col: setattr(ws.Cells(fila, c), "Value", None)
                    )

            self._refrescar_tablas_dinamicas(wb)
            _ejecutar_com_con_reintento(wb.Save)
            _verificar_guardado_com(wb, ruta_archivo)
            guardado = True

            filas, ocupadas, libres, suma_total = _leer_filas_sp(ws, fila_total)
            return EstadoHojaSP(
                archivo=ruta_archivo.name,
                filas=filas,
                filas_ocupadas=ocupadas,
                filas_libres=libres,
                fila_total=fila_total,
                suma_total=suma_total,
            )
        except DominioError:
            raise
        except Exception as exc:
            if _es_error_com(exc):
                raise ArchivoBloqueadoError(MENSAJE_COM_RECHAZADO) from exc
            raise
        finally:
            if wb is not None:
                try:
                    wb.Close(SaveChanges=False if not guardado else True)
                except Exception:  # noqa: BLE001
                    pass
            if excel is not None:
                try:
                    excel.Quit()
                except Exception:  # noqa: BLE001
                    pass
            pythoncom.CoUninitialize()
