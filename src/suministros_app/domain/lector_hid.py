"""Servicio puro de dominio para interpretar lecturas de pistola HID (USB/Bluetooth).

Aplica reglas deterministas del estándar ANSI MH10.8.2 / ISO/IEC 15418 (Data Identifiers
`S`, `(S)`, `1P`, `(1P)`, `(P)`) y defensa OWASP contra Excel Formula Injection delegando
la validación final en `domain/sanitizador.py`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from suministros_app.domain.catalogo_pn import inferir_tipo_desde_pn
from suministros_app.domain.entities import TipoSuministro
from suministros_app.domain.exceptions import DominioError, FormulaInyectadaError
from suministros_app.domain.parser_etiqueta import PATRON_BARCODE_DI_LEXMARK
from suministros_app.domain.sanitizador import (
    PREFIJOS_PELIGROSOS_EXCEL,
    normalizar_pn,
    normalizar_serial,
)

# Equivalentes full-width que Excel/hojas de cálculo pueden normalizar como prefijos de fórmula.
PREFIJOS_FULLWIDTH_PELIGROSOS: tuple[str, ...] = ("\uff1d", "\uff0b", "\uff0d", "\uff20")

# Prefijos ANSI / explícitos admitidos para números de serie.
_PATRON_PREFIJO_SERIAL_ANSI = re.compile(r"^\(S\)\s*(.+)$", re.IGNORECASE)
_PATRON_PREFIJO_SERIAL_EXPLICITO = re.compile(
    r"^(S\s*/\s*N|SN|SERIAL)\s*[:#]\s*(.+)$",
    re.IGNORECASE,
)

# Prefijos ANSI / explícitos admitidos para Part Numbers (PN).
_PATRON_PREFIJO_PN_1P_PAREN = re.compile(r"^\(1P\)\s*(.+)$", re.IGNORECASE)
_PATRON_PREFIJO_PN_P_PAREN = re.compile(r"^\(P\)\s*(.+)$", re.IGNORECASE)
_PATRON_PREFIJO_PN_EXPLICITO = re.compile(
    r"^(P\s*/\s*N|PN)\s*[:#]\s*(.+)$",
    re.IGNORECASE,
)
_PATRON_PREFIJO_PN_DI_1P = re.compile(
    r"^1P([A-Z0-9][A-Z0-9\-_/.]{3,39})$",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class ResultadoLecturaHid:
    """Resultado estructurado e inmutable de normalizar una lectura cruda de pistola HID."""

    valor_crudo: str
    serial: str | None
    pn: str | None
    tipo_sugerido: TipoSuministro | None
    prefijo_limpiado: str | None
    es_pn: bool
    mensaje: str


def _limpiar_transporte_y_validar_formula(crudo: str, *, campo: str) -> str:
    """Elimina sufijos de transporte HID (`\\r`, `\\n`, `\\t`) y bloquea Formula Injection.

    Rechaza cualquier entrada que contenga saltos/tabuladores internos o comience con
    prefijos peligrosos de fórmula (`=`, `+`, `-`, `@` y variantes full-width), incluso
    si iban precedidos por caracteres de control no imprimibles (NUL, GS, RS, EOT).
    """
    if crudo is None:
        raise DominioError(f"La lectura de '{campo}' es obligatoria.")

    # Descartar únicamente delimitadores de fin/inicio de transmisión HID y espacios laterales.
    recortado = crudo.strip(" \r\n\t")

    if any(ch in recortado for ch in ("\r", "\n", "\t")):
        raise FormulaInyectadaError(
            f"La lectura de '{campo}' contiene separadores de control internos no permitidos "
            "(posible inyección de fórmula en Excel)."
        )

    if recortado.startswith(PREFIJOS_PELIGROSOS_EXCEL) or recortado.startswith(
        PREFIJOS_FULLWIDTH_PELIGROSOS
    ):
        raise FormulaInyectadaError(
            f"La lectura de '{campo}' inicia con un carácter peligroso no permitido "
            "(posible inyección de fórmula en Excel)."
        )

    # Eliminar caracteres de control ASCII (< 0x20 y 0x7F, ej. NUL, <GS>, <RS>, <EOT>).
    sin_control = "".join(ch for ch in recortado if 0x20 <= ord(ch) != 0x7F).strip()

    if sin_control.startswith(PREFIJOS_PELIGROSOS_EXCEL) or sin_control.startswith(
        PREFIJOS_FULLWIDTH_PELIGROSOS
    ):
        raise FormulaInyectadaError(
            f"La lectura de '{campo}' inicia con un carácter peligroso tras limpiar "
            "caracteres de control (posible inyección de fórmula en Excel)."
        )

    return sin_control


def normalizar_serial_hid(crudo: str) -> ResultadoLecturaHid:
    """Normaliza una lectura cruda de pistola HID esperada como número de serie (`SERIAL`)."""
    limpio = _limpiar_transporte_y_validar_formula(crudo, campo="serial")
    if not limpio:
        raise DominioError("La lectura del lector está vacía.")

    prefijo_limpiado: str | None = None
    candidato = limpio

    coincidencia_ansi = _PATRON_PREFIJO_SERIAL_ANSI.fullmatch(candidato)
    if coincidencia_ansi:
        prefijo_limpiado = "(S)"
        candidato = coincidencia_ansi.group(1).strip()
    else:
        coincidencia_explicita = _PATRON_PREFIJO_SERIAL_EXPLICITO.fullmatch(candidato)
        if coincidencia_explicita:
            etiqueta = coincidencia_explicita.group(1).upper().replace(" ", "")
            prefijo_limpiado = f"{etiqueta}:"
            candidato = coincidencia_explicita.group(2).strip()

    candidato_mayus = candidato.upper()
    if prefijo_limpiado is None:
        coincidencia_di = PATRON_BARCODE_DI_LEXMARK.fullmatch(candidato_mayus)
        if coincidencia_di:
            prefijo_limpiado = "S"
            candidato_mayus = coincidencia_di.group(1)

    serial_validado = normalizar_serial(candidato_mayus)
    mensaje = (
        f"Serial normalizado (prefijo ANSI '{prefijo_limpiado}' removido)."
        if prefijo_limpiado
        else "Serial válido."
    )

    return ResultadoLecturaHid(
        valor_crudo=crudo,
        serial=serial_validado,
        pn=None,
        tipo_sugerido=None,
        prefijo_limpiado=prefijo_limpiado,
        es_pn=False,
        mensaje=mensaje,
    )


def normalizar_pn_hid(crudo: str) -> ResultadoLecturaHid:
    """Normaliza una lectura cruda de pistola HID esperada como Part Number (`PN`)."""
    limpio = _limpiar_transporte_y_validar_formula(crudo, campo="pn")
    if not limpio:
        raise DominioError("La lectura de Part Number (PN) está vacía.")

    prefijo_limpiado: str | None = None
    candidato = limpio

    coincidencia_1p_paren = _PATRON_PREFIJO_PN_1P_PAREN.fullmatch(candidato)
    if coincidencia_1p_paren:
        prefijo_limpiado = "(1P)"
        candidato = coincidencia_1p_paren.group(1).strip()
    else:
        coincidencia_p_paren = _PATRON_PREFIJO_PN_P_PAREN.fullmatch(candidato)
        if coincidencia_p_paren:
            prefijo_limpiado = "(P)"
            candidato = coincidencia_p_paren.group(1).strip()
        else:
            coincidencia_explicita = _PATRON_PREFIJO_PN_EXPLICITO.fullmatch(candidato)
            if coincidencia_explicita:
                etiqueta = coincidencia_explicita.group(1).upper().replace(" ", "")
                prefijo_limpiado = f"{etiqueta}:"
                candidato = coincidencia_explicita.group(2).strip()
            else:
                coincidencia_di_1p = _PATRON_PREFIJO_PN_DI_1P.fullmatch(candidato)
                if coincidencia_di_1p:
                    prefijo_limpiado = "1P"
                    candidato = coincidencia_di_1p.group(1).strip()

    pn_validado = normalizar_pn(candidato)
    if not pn_validado:
        raise DominioError("El Part Number (PN) no puede estar vacío.")

    tipo_sugerido = inferir_tipo_desde_pn(pn_validado)
    if prefijo_limpiado and tipo_sugerido:
        mensaje = (
            f"PN normalizado (prefijo '{prefijo_limpiado}' removido) · "
            f"Tipo sugerido: {tipo_sugerido.value}."
        )
    elif prefijo_limpiado:
        mensaje = f"PN normalizado (prefijo '{prefijo_limpiado}' removido)."
    elif tipo_sugerido:
        mensaje = f"PN válido · Tipo sugerido: {tipo_sugerido.value}."
    else:
        mensaje = "PN válido."

    return ResultadoLecturaHid(
        valor_crudo=crudo,
        serial=None,
        pn=pn_validado,
        tipo_sugerido=tipo_sugerido,
        prefijo_limpiado=prefijo_limpiado,
        es_pn=True,
        mensaje=mensaje,
    )


def interpretar_lectura_hid(crudo: str, modo_esperado: str = "serial") -> ResultadoLecturaHid:
    """Interpreta una lectura cruda de pistola HID según el modo esperado (`serial` o `pn`)."""
    modo = (modo_esperado or "serial").strip().lower()
    if modo == "serial":
        return normalizar_serial_hid(crudo)
    if modo == "pn":
        return normalizar_pn_hid(crudo)
    raise DominioError(
        f"Modo de interpretación HID no soportado: '{modo_esperado}'. Usa 'serial' o 'pn'."
    )
