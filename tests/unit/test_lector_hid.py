"""Pruebas unitarias para el normalizador de lecturas de pistola HID (`domain/lector_hid.py`)."""

from __future__ import annotations

import pytest

from suministros_app.domain.entities import TipoSuministro
from suministros_app.domain.exceptions import DominioError, FormulaInyectadaError
from suministros_app.domain.lector_hid import (
    interpretar_lectura_hid,
    normalizar_pn_hid,
    normalizar_serial_hid,
)


class TestNormalizarSerialHid:
    """Valida limpieza ANSI MH10.8.2, caracteres de control y defensa OWASP para seriales HID."""

    def test_serial_lexmark_con_prefijo_di_s_y_crlf(self) -> None:
        resultado = normalizar_serial_hid("SCAB250972E8E\r\n")

        assert resultado.serial == "CAB250972E8E"
        assert resultado.prefijo_limpiado == "S"
        assert resultado.pn is None
        assert resultado.tipo_sugerido is None
        assert resultado.es_pn is False
        assert resultado.valor_crudo == "SCAB250972E8E\r\n"

    def test_serial_con_prefijo_parentesis_s_y_tab(self) -> None:
        resultado = normalizar_serial_hid("(S)CAB250972E8E\t")

        assert resultado.serial == "CAB250972E8E"
        assert resultado.prefijo_limpiado == "(S)"
        assert resultado.es_pn is False

    def test_serial_con_prefijo_explicito_sn_dos_puntos(self) -> None:
        resultado = normalizar_serial_hid("S/N: CAB261040670")

        assert resultado.serial == "CAB261040670"
        assert resultado.prefijo_limpiado == "S/N:"
        assert resultado.es_pn is False

    @pytest.mark.parametrize("serial_crudo", ["SN12345678", "CAB25216383B"])
    def test_serial_generico_sin_prefijo_ansi_se_conserva_intacto(self, serial_crudo: str) -> None:
        resultado = normalizar_serial_hid(serial_crudo)

        assert resultado.serial == serial_crudo
        assert resultado.prefijo_limpiado is None
        assert resultado.es_pn is False

    def test_caracteres_de_control_ascii_eliminados_limpiamente(self) -> None:
        resultado = normalizar_serial_hid("\x00\x02SCAB250972E8E\x03\r\n\t")

        assert resultado.serial == "CAB250972E8E"
        assert resultado.prefijo_limpiado == "S"

    @pytest.mark.parametrize(
        "payload_peligroso",
        [
            "=SUM(A1)",
            "+1+1",
            "-2",
            "@SUM",
            "\uff1dSUM",
            "\x00=SUM(A1)",
            "CAB250972E8E\t=SUM(A1)",
        ],
    )
    def test_rechaza_formula_injection_owasp_en_serial(self, payload_peligroso: str) -> None:
        with pytest.raises(FormulaInyectadaError):
            normalizar_serial_hid(payload_peligroso)

    @pytest.mark.parametrize(
        "entrada_invalida",
        [
            "",
            "   \r\n\t",
            "\x00\x02\x03",
            "CAB2509$#!",
            "CAB 2509",
            "A" * 65,
        ],
    )
    def test_rechaza_cadena_vacia_o_caracteres_prohibidos(self, entrada_invalida: str) -> None:
        with pytest.raises(DominioError):
            normalizar_serial_hid(entrada_invalida)


class TestNormalizarPnHid:
    """Valida limpieza de prefijos ANSI de Part Number (PN) e inferencia de tipo HVQ."""

    def test_pn_con_prefijo_di_1p_y_crlf(self) -> None:
        resultado = normalizar_pn_hid("1P56F4U00\r\n")

        assert resultado.pn == "56F4U00"
        assert resultado.serial is None
        assert resultado.prefijo_limpiado == "1P"
        assert resultado.tipo_sugerido == TipoSuministro.TONER
        assert resultado.es_pn is True

    @pytest.mark.parametrize(
        ("crudo", "pn_esperado", "prefijo_esperado", "tipo_esperado"),
        [
            ("(P)50F0Z00", "50F0Z00", "(P)", TipoSuministro.UNIDAD_IMAGEN),
            ("(1P)66S0Z00", "66S0Z00", "(1P)", TipoSuministro.UNIDAD_IMAGEN),
            ("P/N: 58D4U00", "58D4U00", "P/N:", TipoSuministro.TONER),
            ("1P66S4X00", "66S4X00", "1P", TipoSuministro.TONER),
            ("(P)50F4X00", "50F4X00", "(P)", TipoSuministro.TONER),
            ("P/N: 56F0Z00", "56F0Z00", "P/N:", TipoSuministro.UNIDAD_IMAGEN),
        ],
    )
    def test_pn_prefijos_ansi_y_explicito_con_inferencia_de_tipo(
        self,
        crudo: str,
        pn_esperado: str,
        prefijo_esperado: str,
        tipo_esperado: TipoSuministro,
    ) -> None:
        resultado = normalizar_pn_hid(crudo)

        assert resultado.pn == pn_esperado
        assert resultado.prefijo_limpiado == prefijo_esperado
        assert resultado.tipo_sugerido == tipo_esperado
        assert resultado.es_pn is True

    @pytest.mark.parametrize(
        "payload_peligroso",
        [
            "=SUM(A1)",
            "+1+1",
            "-2",
            "@SUM",
            "\uff1dSUM",
            "\x02=CMD|' /C calc'!A0",
        ],
    )
    def test_rechaza_formula_injection_owasp_en_pn(self, payload_peligroso: str) -> None:
        with pytest.raises(FormulaInyectadaError):
            normalizar_pn_hid(payload_peligroso)

    def test_rechaza_pn_vacio(self) -> None:
        with pytest.raises(DominioError):
            normalizar_pn_hid("   \r\n")


class TestInterpretarLecturaHid:
    """Valida el despachador `interpretar_lectura_hid` para modos `serial`, `pn` e inválido."""

    def test_modo_serial(self) -> None:
        resultado = interpretar_lectura_hid("SCAB250972E8E\r\n", modo_esperado="serial")

        assert resultado.serial == "CAB250972E8E"
        assert resultado.pn is None
        assert resultado.es_pn is False

    def test_modo_pn(self) -> None:
        resultado = interpretar_lectura_hid("1P56F4U00\r\n", modo_esperado="pn")

        assert resultado.pn == "56F4U00"
        assert resultado.serial is None
        assert resultado.tipo_sugerido == TipoSuministro.TONER
        assert resultado.es_pn is True

    def test_modo_invalido_lanza_dominio_error(self) -> None:
        with pytest.raises(DominioError):
            interpretar_lectura_hid("CAB250972E8E", modo_esperado="desconocido")
