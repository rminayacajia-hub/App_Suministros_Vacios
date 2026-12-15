"""Catálogo inmutable de Part Numbers (PN) frecuentes en HVQ y su tipo de suministro."""

from __future__ import annotations

from types import MappingProxyType

from suministros_app.domain.entities import TipoSuministro

CATALOGO_PN_HVQ: MappingProxyType[str, TipoSuministro] = MappingProxyType(
    {
        # Tóneres Lexmark frecuentes en HVQ
        "56F4H00": TipoSuministro.TONER,
        "58D4U00": TipoSuministro.TONER,
        "66S4X00": TipoSuministro.TONER,
        "50F4X00": TipoSuministro.TONER,
        # Unidades de imagen Lexmark frecuentes en HVQ
        "50F0Z00": TipoSuministro.UNIDAD_IMAGEN,
        "56F0Z00": TipoSuministro.UNIDAD_IMAGEN,
        "66S0Z00": TipoSuministro.UNIDAD_IMAGEN,
    }
)


def inferir_tipo_desde_pn(pn: str | None) -> TipoSuministro | None:
    """Retorna el `TipoSuministro` asociado a un Part Number del catálogo HVQ."""
    if not pn:
        return None
    clave = pn.strip().upper()
    if not clave:
        return None
    return CATALOGO_PN_HVQ.get(clave)


def listar_catalogo_pn() -> list[dict[str, str]]:
    """Retorna el catálogo ordenado de PNs conocidos y su tipo de suministro."""
    return [
        {"pn": pn, "tipo_producto": tipo.value}
        for pn, tipo in sorted(CATALOGO_PN_HVQ.items(), key=lambda par: par[0])
    ]
