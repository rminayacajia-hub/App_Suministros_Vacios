"""Capa de dominio: entidades, puertos, excepciones y reglas puras de negocio."""

from suministros_app.domain.catalogo_pn import (
    CATALOGO_PN_HVQ,
    inferir_tipo_desde_pn,
    listar_catalogo_pn,
)
from suministros_app.domain.entities import (
    CandidatoSerial,
    EstadoHojaSP,
    FilaRecoleccion,
    InfoRespaldo,
    ItemLoteRegistro,
    ResultadoExtraccion,
    ResultadoItemLote,
    ResultadoRegistro,
    ResultadoRegistroLote,
    SolicitudRegistro,
    TipoSuministro,
)
from suministros_app.domain.exceptions import (
    ArchivoBloqueadoError,
    ArchivoNoEncontradoError,
    DominioError,
    EstructuraExcelInvalidaError,
    FormulaInyectadaError,
    ImagenInvalidaError,
    RutaInvalidaError,
    SerialDuplicadoError,
)
from suministros_app.domain.lector_hid import (
    ResultadoLecturaHid,
    interpretar_lectura_hid,
    normalizar_pn_hid,
    normalizar_serial_hid,
)
from suministros_app.domain.ports import (
    IExtractorSuministro,
    IGestorRespaldos,
    IRepositorioExcel,
    IValidadorImagen,
)

__all__ = [
    "ArchivoBloqueadoError",
    "ArchivoNoEncontradoError",
    "CATALOGO_PN_HVQ",
    "CandidatoSerial",
    "DominioError",
    "EstadoHojaSP",
    "EstructuraExcelInvalidaError",
    "FilaRecoleccion",
    "FormulaInyectadaError",
    "IExtractorSuministro",
    "IGestorRespaldos",
    "IRepositorioExcel",
    "IValidadorImagen",
    "ImagenInvalidaError",
    "InfoRespaldo",
    "ItemLoteRegistro",
    "ResultadoExtraccion",
    "ResultadoItemLote",
    "ResultadoLecturaHid",
    "ResultadoRegistro",
    "ResultadoRegistroLote",
    "RutaInvalidaError",
    "SerialDuplicadoError",
    "SolicitudRegistro",
    "TipoSuministro",
    "inferir_tipo_desde_pn",
    "interpretar_lectura_hid",
    "listar_catalogo_pn",
    "normalizar_pn_hid",
    "normalizar_serial_hid",
]
