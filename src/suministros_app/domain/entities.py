"""Entidades y objetos de valor de la capa de dominio."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class TipoSuministro(StrEnum):
    """Tipos válidos de suministros vacíos recolectables."""

    TONER = "Tóner"
    UNIDAD_IMAGEN = "Unidad de imagen"
    FUSOR = "Fusor"


@dataclass(frozen=True, slots=True)
class CandidatoSerial:
    """Representa un posible número de serie extraído de una fotografía."""

    valor: str
    fuente: str
    confianza: float
    formato_codigo: str | None = None


@dataclass(frozen=True, slots=True)
class ResultadoExtraccion:
    """Resultado completo del análisis de la etiqueta de un suministro."""

    serial_principal: str | None
    candidatos: list[CandidatoSerial] = field(default_factory=list)
    tipo_sugerido: TipoSuministro | None = None
    pn_sugerido: str | None = None
    metodo: str = "ninguno"
    confianza: float = 0.0
    texto_ocr_resumen: str = ""
    advertencia: str | None = None


@dataclass(frozen=True, slots=True)
class FilaRecoleccion:
    """Representa una fila de datos dentro de la hoja `SP` del Excel."""

    numero_fila: int
    fecha: str | None = None
    sp: str | None = None
    contacto: str | None = None
    telefono: str | None = None
    direccion: str | None = None
    ciudad: str | None = None
    serial: str | None = None
    tipo_producto: str | None = None
    pn: str | None = None
    cantidad: int | None = None


@dataclass(frozen=True, slots=True)
class SolicitudRegistro:
    """Datos validados solicitados para registrar un suministro en Excel."""

    archivo: str
    serial: str
    tipo_producto: TipoSuministro | None = None
    pn: str | None = None
    cantidad: int = 1
    permitir_duplicado: bool = False


@dataclass(frozen=True, slots=True)
class ResultadoRegistro:
    """Confirmación detallada tras escribir un suministro en la hoja `SP`."""

    archivo: str
    fila_escrita: int
    fila_creada: bool
    fila_total: int
    suma_total: int
    serial: str
    tipo_producto: str | None
    pn: str | None
    cantidad: int
    ruta_respaldo: str
    sha256_respaldo: str


@dataclass(frozen=True, slots=True)
class EstadoHojaSP:
    """Instantánea del estado actual de la hoja `SP` de un archivo Excel."""

    archivo: str
    filas: list[FilaRecoleccion]
    filas_ocupadas: int
    filas_libres: int
    fila_total: int
    suma_total: int


@dataclass(frozen=True, slots=True)
class InfoRespaldo:
    """Metadatos de una copia de seguridad generada antes de modificar un Excel."""

    ruta: Path
    sha256: str


@dataclass(frozen=True, slots=True)
class ItemLoteRegistro:
    """Elemento individual de una solicitud de registro por lote."""

    serial: str
    tipo_producto: TipoSuministro | None = None
    pn: str | None = None
    cantidad: int = 1
    permitir_duplicado: bool = False


@dataclass(frozen=True, slots=True)
class ResultadoItemLote:
    """Resultado individual de procesar un ítem dentro de un registro por lote."""

    indice: int
    serial: str
    estado: str  # "registrado" | "duplicado" | "error"
    fila_escrita: int | None = None
    fila_creada: bool = False
    mensaje: str = ""
    fila_existente: int | None = None


@dataclass(frozen=True, slots=True)
class ResultadoRegistroLote:
    """Resumen consolidado tras procesar un lote de suministros sobre un archivo Excel."""

    archivo: str
    total_recibidos: int
    total_registrados: int
    total_duplicados: int
    total_errores: int
    filas_nuevas_creadas: int
    fila_total: int
    suma_total: int
    ruta_respaldo: str
    sha256_respaldo: str
    items: list[ResultadoItemLote] = field(default_factory=list)
