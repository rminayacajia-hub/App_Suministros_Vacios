"""Pruebas unitarias para sanitización OWASP Formula Injection y normalización."""

from __future__ import annotations

import pytest

from suministros_app.domain.exceptions import DominioError, FormulaInyectadaError
from suministros_app.domain.sanitizador import (
    es_valor_formula_peligrosa,
    normalizar_pn,
    normalizar_serial,
    sanitizar_texto_celda,
)


class TestFormulaInjection:
    """Verifica la detección y bloqueo de prefijos peligrosos en celdas Excel."""

    @pytest.mark.parametrize(
        "payload",
        [
            "=SUM(A1:A10)",
            "+SUM(A1:A10)",
            "-2+3*A1",
            "@SUM(1+1)",
            "\t=1+1",
            "\r=1+1",
            "\n=1+1",
            'ABC\n=HYPERLINK("http://example.com")',
            "ABC\rDEF",
            "ABC\tDEF",
        ],
    )
    def test_detecta_y_rechaza_formula_peligrosa(self, payload: str) -> None:
        assert es_valor_formula_peligrosa(payload) is True
        with pytest.raises(FormulaInyectadaError):
            sanitizar_texto_celda(payload, campo="serial", rechazar_peligrosos=True)

    def test_neutraliza_con_comilla_simple_si_no_se_rechaza(self) -> None:
        assert sanitizar_texto_celda("=SUM(A1:A2)", rechazar_peligrosos=False) == "'=SUM(A1:A2)"
        assert sanitizar_texto_celda("+12345", rechazar_peligrosos=False) == "'+12345"
        assert sanitizar_texto_celda("-ABC", rechazar_peligrosos=False) == "'-ABC"
        assert sanitizar_texto_celda("@test", rechazar_peligrosos=False) == "'@test"
        assert sanitizar_texto_celda("CAD\t123\n456", rechazar_peligrosos=False) == "CAD 123 456"

    def test_valores_seguros_no_se_marcan_como_formula(self) -> None:
        assert es_valor_formula_peligrosa("") is False
        assert es_valor_formula_peligrosa("CAD2411998877") is False
        assert sanitizar_texto_celda("  CAD-2411/99  ") == "CAD-2411/99"


class TestNormalizarSerial:
    """Verifica la normalización y validación estricta de números de serie."""

    def test_normaliza_mayusculas_y_separadores_permitidos(self) -> None:
        assert normalizar_serial("  cad-2411_99/88.77  ") == "CAD-2411_99/88.77"

    @pytest.mark.parametrize("invalido", ["", "   "])
    def test_rechaza_serial_vacio(self, invalido: str) -> None:
        with pytest.raises(DominioError):
            normalizar_serial(invalido)

    def test_rechaza_serial_none(self) -> None:
        with pytest.raises(DominioError):
            normalizar_serial(None)  # type: ignore[arg-type]

    @pytest.mark.parametrize("payload", ["=1+1", "+ABC123", "-ABC123", "@ABC123", "ABC\n123"])
    def test_rechaza_serial_con_inyeccion_formula(self, payload: str) -> None:
        with pytest.raises(FormulaInyectadaError):
            normalizar_serial(payload)

    def test_rechaza_serial_con_longitud_excedida(self) -> None:
        with pytest.raises(DominioError):
            normalizar_serial("A" * 65)

    @pytest.mark.parametrize("invalido", ["CAD 12345", "CAD$123", "CAD;DROP", "CAD*99"])
    def test_rechaza_caracteres_no_permitidos(self, invalido: str) -> None:
        with pytest.raises(DominioError):
            normalizar_serial(invalido)


class TestNormalizarPn:
    """Verifica la normalización y validación de Part Numbers opcionales."""

    def test_retorna_none_para_valores_vacios(self) -> None:
        assert normalizar_pn(None) is None
        assert normalizar_pn("") is None
        assert normalizar_pn("   ") is None

    def test_normaliza_pn_valido(self) -> None:
        assert normalizar_pn("  78c4uk0 ") == "78C4UK0"
        assert normalizar_pn("50f4u00") == "50F4U00"

    @pytest.mark.parametrize("payload", ["=HYPERLINK()", "+50F4U00", "-78C4UK0", "@REF", "50F\t00"])
    def test_rechaza_pn_con_inyeccion_formula(self, payload: str) -> None:
        with pytest.raises(FormulaInyectadaError):
            normalizar_pn(payload)

    def test_rechaza_pn_excede_longitud(self) -> None:
        with pytest.raises(DominioError):
            normalizar_pn("P" * 41)

    def test_rechaza_pn_caracteres_invalidos(self) -> None:
        with pytest.raises(DominioError):
            normalizar_pn("78C4 UK0!")
