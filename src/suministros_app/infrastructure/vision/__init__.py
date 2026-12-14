"""Adaptadores de visión artificial local (OpenCV, zxing-cpp y Tesseract OCR)."""

from suministros_app.infrastructure.vision.extractor_compuesto import ExtractorCompuestoSuministro
from suministros_app.infrastructure.vision.extractor_local import ExtractorLocalBarcodeOcr
from suministros_app.infrastructure.vision.preprocesador_cv import PreprocesadorImagenCV

__all__ = [
    "ExtractorCompuestoSuministro",
    "ExtractorLocalBarcodeOcr",
    "PreprocesadorImagenCV",
]
