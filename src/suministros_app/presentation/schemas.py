"""Esquemas Pydantic (DTOs) de entrada y salida para la API REST."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from suministros_app.domain.entities import (
    CandidatoSerial,
    EstadoHojaSP,
    FilaRecoleccion,
    ResultadoExtraccion,
    ResultadoItemLote,
    ResultadoRegistro,
    ResultadoRegistroLote,
    TipoSuministro,
)
from suministros_app.domain.lector_hid import ResultadoLecturaHid


class HealthResponse(BaseModel):
    """Respuesta del endpoint de salud del servicio."""

    estado: str = "ok"
    version: str
    directorio_excel: str
    modo_extraccion: str = "local"


class ListaArchivosResponse(BaseModel):
    """Listado de archivos Excel detectados en la carpeta operativa."""

    archivos: list[str]
    total: int
    archivo_hoy: str = ""


class CandidatoSerialResponse(BaseModel):
    """Candidato individual detectado durante el escaneo de la fotografía."""

    valor: str
    fuente: str
    confianza: float
    formato_codigo: str | None = None

    @classmethod
    def desde_entidad(cls, entidad: CandidatoSerial) -> CandidatoSerialResponse:
        """Convierte una entidad `CandidatoSerial` a DTO de respuesta."""
        return cls(
            valor=entidad.valor,
            fuente=entidad.fuente,
            confianza=entidad.confianza,
            formato_codigo=entidad.formato_codigo,
        )


class ResultadoExtraccionResponse(BaseModel):
    """Respuesta del análisis de fotografía de etiqueta de suministro."""

    serial_principal: str | None
    candidatos: list[CandidatoSerialResponse]
    tipo_sugerido: TipoSuministro | None
    pn_sugerido: str | None
    metodo: str
    confianza: float
    texto_ocr_resumen: str
    advertencia: str | None = None

    @classmethod
    def desde_entidad(cls, entidad: ResultadoExtraccion) -> ResultadoExtraccionResponse:
        """Convierte una entidad `ResultadoExtraccion` a DTO de respuesta."""
        return cls(
            serial_principal=entidad.serial_principal,
            candidatos=[CandidatoSerialResponse.desde_entidad(c) for c in entidad.candidatos],
            tipo_sugerido=entidad.tipo_sugerido,
            pn_sugerido=entidad.pn_sugerido,
            metodo=entidad.metodo,
            confianza=entidad.confianza,
            texto_ocr_resumen=entidad.texto_ocr_resumen,
            advertencia=entidad.advertencia,
        )


class FilaRecoleccionResponse(BaseModel):
    """Representación serializable de una fila de la hoja `SP`."""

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

    @classmethod
    def desde_entidad(cls, entidad: FilaRecoleccion) -> FilaRecoleccionResponse:
        """Convierte una entidad `FilaRecoleccion` a DTO de respuesta."""
        return cls(
            numero_fila=entidad.numero_fila,
            fecha=entidad.fecha,
            sp=entidad.sp,
            contacto=entidad.contacto,
            telefono=entidad.telefono,
            direccion=entidad.direccion,
            ciudad=entidad.ciudad,
            serial=entidad.serial,
            tipo_producto=entidad.tipo_producto,
            pn=entidad.pn,
            cantidad=entidad.cantidad,
        )


class EstadoHojaSPResponse(BaseModel):
    """Estado actual de la hoja `SP` incluyendo filas y totales."""

    archivo: str
    filas: list[FilaRecoleccionResponse]
    filas_ocupadas: int
    filas_libres: int
    fila_total: int
    suma_total: int

    @classmethod
    def desde_entidad(cls, entidad: EstadoHojaSP) -> EstadoHojaSPResponse:
        """Convierte una entidad `EstadoHojaSP` a DTO de respuesta."""
        return cls(
            archivo=entidad.archivo,
            filas=[FilaRecoleccionResponse.desde_entidad(f) for f in entidad.filas],
            filas_ocupadas=entidad.filas_ocupadas,
            filas_libres=entidad.filas_libres,
            fila_total=entidad.fila_total,
            suma_total=entidad.suma_total,
        )


class SolicitudRegistroRequest(BaseModel):
    """Payload JSON enviado por el usuario para registrar un suministro en Excel."""

    archivo: str = Field(
        ...,
        min_length=1,
        description="Nombre del archivo Excel en Suministros_Vacios/.",
    )
    serial: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Número de serie a registrar.",
    )
    tipo_producto: TipoSuministro | None = Field(
        default=None,
        description="Tipo de suministro (Tóner, Unidad de imagen o Fusor).",
    )
    pn: str | None = Field(default=None, max_length=40, description="Part Number opcional.")
    cantidad: int = Field(default=1, ge=1, le=999, description="Cantidad de unidades.")
    permitir_duplicado: bool = Field(
        default=False,
        description="Si es True, permite registrar aunque el serial ya exista en la hoja SP.",
    )


class ResultadoRegistroResponse(BaseModel):
    """Confirmación devuelta tras escribir un registro en la hoja `SP`."""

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

    @classmethod
    def desde_entidad(cls, entidad: ResultadoRegistro) -> ResultadoRegistroResponse:
        """Convierte una entidad `ResultadoRegistro` a DTO de respuesta."""
        return cls(
            archivo=entidad.archivo,
            fila_escrita=entidad.fila_escrita,
            fila_creada=entidad.fila_creada,
            fila_total=entidad.fila_total,
            suma_total=entidad.suma_total,
            serial=entidad.serial,
            tipo_producto=entidad.tipo_producto,
            pn=entidad.pn,
            cantidad=entidad.cantidad,
            ruta_respaldo=entidad.ruta_respaldo,
            sha256_respaldo=entidad.sha256_respaldo,
        )


class CatalogoPnItemResponse(BaseModel):
    """Entrada individual del catálogo de PNs conocidos de HVQ."""

    pn: str
    tipo_producto: str


class CatalogoPnResponse(BaseModel):
    """Catálogo completo de Part Numbers frecuentes de HVQ."""

    items: list[CatalogoPnItemResponse]
    total: int


class ArchivoHoyResponse(BaseModel):
    """Respuesta tras verificar o crear el archivo diario oficial HVQ."""

    archivo: str
    creado: bool
    archivos: list[str]


class ItemLoteRequest(BaseModel):
    """Registro individual dentro de una solicitud de carga por lote."""

    serial: str = Field(..., min_length=1, max_length=64, description="Número de serie.")
    tipo_producto: TipoSuministro | None = Field(
        default=None,
        description="Tipo de suministro.",
    )
    pn: str | None = Field(default=None, max_length=40, description="Part Number opcional.")
    cantidad: int = Field(default=1, ge=1, le=999, description="Cantidad de unidades.")
    permitir_duplicado: bool = Field(
        default=False,
        description="Permite duplicado solo para este ítem.",
    )


class SolicitudRegistroLoteRequest(BaseModel):
    """Payload JSON para registrar un lote de suministros en una sola operación."""

    archivo: str = Field(
        ...,
        min_length=1,
        description="Nombre del archivo Excel en Suministros_Vacios/.",
    )
    permitir_duplicados: bool = Field(
        default=False,
        description="Si es False, omite duplicados automáticamente y continúa con el resto.",
    )
    registros: list[ItemLoteRequest] = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Lista de suministros a registrar en orden.",
    )


class ResultadoItemLoteResponse(BaseModel):
    """Estado detallado de un ítem procesado dentro del lote."""

    indice: int
    serial: str
    estado: str
    fila_escrita: int | None = None
    fila_creada: bool = False
    mensaje: str = ""
    fila_existente: int | None = None

    @classmethod
    def desde_entidad(cls, entidad: ResultadoItemLote) -> ResultadoItemLoteResponse:
        """Convierte una entidad `ResultadoItemLote` a DTO de respuesta."""
        return cls(
            indice=entidad.indice,
            serial=entidad.serial,
            estado=entidad.estado,
            fila_escrita=entidad.fila_escrita,
            fila_creada=entidad.fila_creada,
            mensaje=entidad.mensaje,
            fila_existente=entidad.fila_existente,
        )


class ResultadoRegistroLoteResponse(BaseModel):
    """Resumen consolidado devuelto tras registrar un lote de suministros."""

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
    items: list[ResultadoItemLoteResponse]

    @classmethod
    def desde_entidad(cls, entidad: ResultadoRegistroLote) -> ResultadoRegistroLoteResponse:
        """Convierte una entidad `ResultadoRegistroLote` a DTO de respuesta."""
        return cls(
            archivo=entidad.archivo,
            total_recibidos=entidad.total_recibidos,
            total_registrados=entidad.total_registrados,
            total_duplicados=entidad.total_duplicados,
            total_errores=entidad.total_errores,
            filas_nuevas_creadas=entidad.filas_nuevas_creadas,
            fila_total=entidad.fila_total,
            suma_total=entidad.suma_total,
            ruta_respaldo=entidad.ruta_respaldo,
            sha256_respaldo=entidad.sha256_respaldo,
            items=[ResultadoItemLoteResponse.desde_entidad(it) for it in entidad.items],
        )


class SolicitudLimpiarRegistrosRequest(BaseModel):
    """Payload JSON para limpiar los registros de la hoja `SP` de un archivo Excel."""

    archivo: str = Field(
        ...,
        min_length=1,
        description="Nombre del archivo Excel en Suministros_Vacios/.",
    )


class ResultadoLimpiarRegistrosResponse(BaseModel):
    """Confirmación devuelta tras limpiar la hoja `SP` con respaldo previo."""

    estado: EstadoHojaSPResponse
    ruta_respaldo: str
    mensaje: str


class SolicitudLecturaHidRequest(BaseModel):
    """Payload JSON con la lectura cruda capturada desde una pistola HID."""

    lectura: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Cadena cruda enviada por el lector de código de barras (pistola HID).",
    )
    modo_esperado: Literal["serial", "pn"] = Field(
        default="serial",
        description="Tipo de dato esperado en la lectura ('serial' o 'pn').",
    )


class ResultadoLecturaHidResponse(BaseModel):
    """Resultado normalizado y validado de una lectura proveniente de pistola HID."""

    valor_crudo: str
    serial: str | None = None
    pn: str | None = None
    tipo_sugerido: TipoSuministro | None = None
    prefijo_limpiado: str | None = None
    es_pn: bool = False
    mensaje: str

    @classmethod
    def desde_entidad(cls, entidad: ResultadoLecturaHid) -> ResultadoLecturaHidResponse:
        """Convierte una entidad `ResultadoLecturaHid` a DTO de respuesta."""
        return cls(
            valor_crudo=entidad.valor_crudo,
            serial=entidad.serial,
            pn=entidad.pn,
            tipo_sugerido=entidad.tipo_sugerido,
            prefijo_limpiado=entidad.prefijo_limpiado,
            es_pn=entidad.es_pn,
            mensaje=entidad.mensaje,
        )


class SolicitudSistemaRequest(BaseModel):
    """Payload de control local para heartbeat, cierre de pestaña y salida manual."""

    client_id: str = Field(
        ...,
        min_length=4,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]{4,64}$",
        description="Identificador único de la pestaña del navegador.",
    )
    token: str = Field(
        ...,
        min_length=16,
        max_length=128,
        description="Token efímero de sesión local.",
    )


class EstadoSistemaResponse(BaseModel):
    """Respuesta de estado de los endpoints locales de ciclo de vida."""

    estado: str = "ok"
    clientes_activos: int
    auto_apagado_activo: bool
    apagado_solicitado: bool = False
