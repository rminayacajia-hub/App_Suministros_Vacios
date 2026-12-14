"""Catálogo inmutable de Part Numbers (PN) frecuentes en HVQ y su tipo de suministro."""

from __future__ import annotations

from types import MappingProxyType

from suministros_app.domain.entities import TipoSuministro

CATALOGO_PN_HVQ: MappingProxyType[str, TipoSuministro] = MappingProxyType(
    {
        # Tóneres Lexmark frecuentes en HVQ (evidenciados en Hoja1 y series compatibles)
        "78C4UK0": TipoSuministro.TONER,
        "78C4UC0": TipoSuministro.TONER,
        "78C4UM0": TipoSuministro.TONER,
        "78C4UY0": TipoSuministro.TONER,
        "50F4U00": TipoSuministro.TONER,
        "50F4H00": TipoSuministro.TONER,
        "50F4X00": TipoSuministro.TONER,
        "56F4U00": TipoSuministro.TONER,
        "56F4H00": TipoSuministro.TONER,
        "56F4X00": TipoSuministro.TONER,
        "58D4U00": TipoSuministro.TONER,
        "58D4H00": TipoSuministro.TONER,
        "58D4X00": TipoSuministro.TONER,
        "55B4U00": TipoSuministro.TONER,
        "55B4H00": TipoSuministro.TONER,
        # Unidades de imagen Lexmark frecuentes
        "50F0Z00": TipoSuministro.UNIDAD_IMAGEN,
        "56F0Z00": TipoSuministro.UNIDAD_IMAGEN,
        "58D0Z00": TipoSuministro.UNIDAD_IMAGEN,
        "55B0ZA0": TipoSuministro.UNIDAD_IMAGEN,
        "78C0Z10": TipoSuministro.UNIDAD_IMAGEN,
        "78C0Z50": TipoSuministro.UNIDAD_IMAGEN,
        # Fusores / kits de mantenimiento Lexmark frecuentes
        "40X7743": TipoSuministro.FUSOR,
        "40X8016": TipoSuministro.FUSOR,
        "41X0252": TipoSuministro.FUSOR,
        "41X1115": TipoSuministro.FUSOR,
        "41X2233": TipoSuministro.FUSOR,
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
