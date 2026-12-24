"""Pruebas unitarias para el parser heurístico de etiquetas de suministros."""

from __future__ import annotations

import pytest

from suministros_app.domain.entities import TipoSuministro
from suministros_app.domain.parser_etiqueta import ParserEtiquetaSuministro


class TestParserEtiquetaSuministro:
    """Valida separación SERIAL vs PN y clasificación de tipo de suministro."""

    def setup_method(self) -> None:
        self.parser = ParserEtiquetaSuministro()

    @pytest.mark.parametrize(
        ("pn_lexmark", "serial_esperado"),
        [
            ("78C4UK0", "CAD2411998877"),
            ("50F4U00", "LXK2026001122"),
            ("56F4U00", "SN9988776655A"),
        ],
    )
    def test_separa_serial_y_pn_lexmark_desde_ocr(
        self,
        pn_lexmark: str,
        serial_esperado: str,
    ) -> None:
        texto_ocr = (
            "LEXMARK Unison Toner Cartridge\n"
            f"P/N: {pn_lexmark}\n"
            f"S/N: {serial_esperado}\n"
        )
        resultado = self.parser.parsear(codigos_barras=[], texto_ocr=texto_ocr)

        assert resultado.pn_sugerido == pn_lexmark
        assert resultado.serial_principal == serial_esperado
        assert resultado.tipo_sugerido == TipoSuministro.TONER
        assert resultado.metodo == "ocr"

    @pytest.mark.parametrize("pn_lexmark", ["78C4UK0", "50F4U00", "56F4U00"])
    def test_prioriza_serial_sobre_pn_cuando_ambos_vienen_en_barcodes(
        self,
        pn_lexmark: str,
    ) -> None:
        codigos = [
            (pn_lexmark, "Code128"),
            ("CAD2411998877", "Code128"),
        ]
        resultado = self.parser.parsear(codigos_barras=codigos, texto_ocr="Toner Cartridge")

        assert resultado.pn_sugerido == pn_lexmark
        assert resultado.serial_principal == "CAD2411998877"
        assert resultado.metodo == "codigo_barras+ocr"
        assert resultado.confianza >= 0.90

    @pytest.mark.parametrize(
        ("texto", "tipo_esperado"),
        [
            ("Lexmark Return Program Toner Cartridge", TipoSuministro.TONER),
            ("Cartucho de tóner negro alta capacidad", TipoSuministro.TONER),
            ("Black Imaging Unit 50F0Z00", TipoSuministro.UNIDAD_IMAGEN),
            ("Unidad de imagen / Fotoconductor", TipoSuministro.UNIDAD_IMAGEN),
            ("Drum Unit Assembly", TipoSuministro.UNIDAD_IMAGEN),
            ("Fuser Maintenance Kit 110V", TipoSuministro.FUSOR),
            ("Unidad Fusora Original", TipoSuministro.FUSOR),
        ],
    )
    def test_detecta_tipo_suministro(self, texto: str, tipo_esperado: TipoSuministro) -> None:
        assert self.parser.inferir_tipo_suministro(texto) == tipo_esperado

    def test_descarta_palabras_comunes_y_retorna_advertencia_sin_datos(self) -> None:
        resultado = self.parser.parsear(
            codigos_barras=[],
            texto_ocr="LEXMARK TONER CARTRIDGE CHINA BLACK",
        )

        assert resultado.serial_principal is None
        assert resultado.candidatos == []
        assert resultado.metodo == "ninguno"
        assert resultado.advertencia is not None
        assert "No se pudo detectar" in resultado.advertencia

    def test_descarta_prefijos_peligrosos_en_codigos_barras(self) -> None:
        resultado = self.parser.parsear(
            codigos_barras=[("=CMD|CALC", "Code128"), ("CAD99887766", "Code128")],
            texto_ocr="",
        )

        assert resultado.serial_principal == "CAD99887766"
        assert all(c.valor != "=CMD|CALC" for c in resultado.candidatos)

    def test_prefijo_ansi_s_y_barcode_data_identifier_lexmark(self) -> None:
        resultado = self.parser.parsear(
            codigos_barras=[("SCAB250972E8E", "Code128")],
            texto_ocr="(S)CAB250972E8E\nP/N: 56F4U00",
        )

        assert resultado.serial_principal == "CAB250972E8E"
        assert resultado.confianza == 0.98
        assert resultado.pn_sugerido == "56F4U00"
        assert resultado.tipo_sugerido == TipoSuministro.TONER

        valores = [c.valor for c in resultado.candidatos]
        assert valores[0] == "CAB250972E8E"
        assert "SCAB250972E8E" in valores
        secundario = next(c for c in resultado.candidatos if c.valor == "SCAB250972E8E")
        assert secundario.confianza == 0.72

    @pytest.mark.parametrize(
        ("pn", "tipo_esperado"),
        [
            ("56F4U00", TipoSuministro.TONER),
            ("58D4U00", TipoSuministro.TONER),
            ("66S4X00", TipoSuministro.TONER),
            ("50F4X00", TipoSuministro.TONER),
            ("50F0Z00", TipoSuministro.UNIDAD_IMAGEN),
            ("56F0Z00", TipoSuministro.UNIDAD_IMAGEN),
            ("66S0Z00", TipoSuministro.UNIDAD_IMAGEN),
        ],
    )
    def test_infiere_tipo_suministro_desde_catalogo_pn_sin_texto_tipo(
        self,
        pn: str,
        tipo_esperado: TipoSuministro,
    ) -> None:
        resultado = self.parser.parsear(
            codigos_barras=[(pn, "Code128"), ("CAB250972E8E", "Code128")],
            texto_ocr="",
        )

        assert resultado.pn_sugerido == pn
        assert resultado.tipo_sugerido == tipo_esperado
        assert resultado.serial_principal == "CAB250972E8E"
