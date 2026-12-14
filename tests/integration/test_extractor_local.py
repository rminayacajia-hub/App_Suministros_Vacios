"""Pruebas de integración del extractor local (Tesseract 5.5 + ParserEtiquetaSuministro)."""

from __future__ import annotations

from pathlib import Path

import pytest

from suministros_app.config import obtener_settings
from suministros_app.domain.entities import TipoSuministro
from suministros_app.infrastructure.vision.extractor_local import ExtractorLocalBarcodeOcr
from tests.conftest import generar_imagen_etiqueta_bytes


class TestExtractorLocalIntegracion:
    """Valida la extracción OCR real sobre una imagen sintética nítida generada con Pillow."""

    def test_extrae_serial_pn_y_tipo_con_tesseract_real(self) -> None:
        settings = obtener_settings()
        if not Path(settings.tesseract_cmd).is_file():
            pytest.skip(f"Tesseract no encontrado en '{settings.tesseract_cmd}'.")

        imagen_bytes = generar_imagen_etiqueta_bytes(
            [
                "Toner Cartridge",
                "P/N: 78C4UK0",
                "S/N: CAD2411998877",
            ],
            formato="PNG",
        )

        extractor = ExtractorLocalBarcodeOcr(tesseract_cmd=settings.tesseract_cmd)
        resultado = extractor.extraer(imagen_bytes, "etiqueta_sintetica.png")

        assert resultado.serial_principal == "CAD2411998877"
        assert resultado.pn_sugerido == "78C4UK0"
        assert resultado.tipo_sugerido == TipoSuministro.TONER
        assert "ocr" in resultado.metodo
        assert resultado.confianza >= 0.70
