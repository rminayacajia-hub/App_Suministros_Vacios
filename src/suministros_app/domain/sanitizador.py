"""Sanitización de campos y defensa OWASP contra Excel Formula Injection."""

from __future__ import annotations

import re

from suministros_app.domain.exceptions import DominioError, FormulaInyectadaError

PREFIJOS_PELIGROSOS_EXCEL: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r", "\n")
PATRON_IDENTIFICADOR_SEGURO = re.compile(r"^[A-Z0-9\-_/.]+$")


def es_valor_formula_peligrosa(valor: str) -> bool:
    """Determina si una cadena inicia con un prefijo interpretable como fórmula en Excel."""
    if not valor:
        return False
    return valor.startswith(PREFIJOS_PELIGROSOS_EXCEL) or any(
        ch in valor for ch in ("\r", "\n", "\t")
    )


def sanitizar_texto_celda(
    valor: str,
    *,
    campo: str = "campo",
    rechazar_peligrosos: bool = True,
) -> str:
    """Valida o neutraliza texto antes de escribirlo en una celda Excel.

    Si `rechazar_peligrosos` es True, lanza `FormulaInyectadaError` ante prefijos
    peligrosos (`=`, `+`, `-`, `@`, `\\t`, `\\r`, `\\n`). Si es False, prefija con
    comilla simple (`'`) tras eliminar saltos de línea y tabuladores.
    """
    limpio = valor.strip()
    if not limpio:
        return ""

    if es_valor_formula_peligrosa(valor) or es_valor_formula_peligrosa(limpio):
        if rechazar_peligrosos:
            raise FormulaInyectadaError(
                f"El campo '{campo}' contiene un prefijo o carácter no permitido "
                "(posible inyección de fórmula en Excel)."
            )
        limpio = limpio.replace("\r", " ").replace("\n", " ").replace("\t", " ")
        if limpio.startswith(PREFIJOS_PELIGROSOS_EXCEL):
            return f"'{limpio}"

    return limpio


def normalizar_serial(valor: str) -> str:
    """Normaliza y valida un número de serie (`SERIAL`) para almacenamiento seguro."""
    if valor is None:
        raise DominioError("El número de serie es obligatorio.")

    sanitizado = sanitizar_texto_celda(valor, campo="serial", rechazar_peligrosos=True)
    normalizado = sanitizado.upper()

    if not normalizado:
        raise DominioError("El número de serie no puede estar vacío.")

    if len(normalizado) > 64:
        raise DominioError(
            "El número de serie excede la longitud máxima permitida (64 caracteres)."
        )

    if not PATRON_IDENTIFICADOR_SEGURO.fullmatch(normalizado):
        raise DominioError(
            "El número de serie solo puede contener letras (A-Z), dígitos (0-9) "
            "y los separadores '-', '_', '/', '.'."
        )

    return normalizado


def normalizar_pn(valor: str | None) -> str | None:
    """Normaliza y valida un Part Number (`PN`) opcional."""
    if valor is None:
        return None

    limpio = valor.strip()
    if not limpio:
        return None

    sanitizado = sanitizar_texto_celda(valor, campo="pn", rechazar_peligrosos=True)
    normalizado = sanitizado.upper()

    if len(normalizado) > 40:
        raise DominioError("El Part Number (PN) excede la longitud máxima permitida (40).")

    if not PATRON_IDENTIFICADOR_SEGURO.fullmatch(normalizado):
        raise DominioError(
            "El Part Number (PN) solo puede contener letras (A-Z), dígitos (0-9) "
            "y los separadores '-', '_', '/', '.'."
        )

    return normalizado
