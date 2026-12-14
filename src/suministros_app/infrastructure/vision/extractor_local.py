"""Extractor 100% local basado en zxing-cpp (barcodes 1D/2D) + Tesseract OCR."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pytesseract
import zxingcpp

from suministros_app.domain.entities import ResultadoExtraccion
from suministros_app.domain.parser_etiqueta import ParserEtiquetaSuministro
from suministros_app.infrastructure.vision.preprocesador_cv import PreprocesadorImagenCV

logger = logging.getLogger(__name__)


class ExtractorLocalBarcodeOcr:
    """Extrae seriales, PNs y tipo de suministro de forma completamente local y offline."""

    def __init__(
        self,
        tesseract_cmd: str = r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        preprocesador: PreprocesadorImagenCV | None = None,
        parser: ParserEtiquetaSuministro | None = None,
    ) -> None:
        self._tesseract_cmd = tesseract_cmd
        self._preprocesador = preprocesador or PreprocesadorImagenCV()
        self._parser = parser or ParserEtiquetaSuministro()

        if tesseract_cmd and Path(tesseract_cmd).is_file():
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    def _leer_codigos_barras(self, gris: np.ndarray) -> list[tuple[str, str]]:
        """Ejecuta zxing-cpp sobre variantes preprocesadas y rotaciones."""
        encontrados: dict[str, str] = {}

        for angulo, variante in self._preprocesador.generar_variantes_barcode(gris):
            try:
                resultados = zxingcpp.read_barcodes(variante)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Error al decodificar barcodes en ángulo %s: %s", angulo, exc)
                continue

            for simbolo in resultados:
                texto = (simbolo.text or "").strip()
                if texto and texto not in encontrados:
                    encontrados[texto] = str(simbolo.format).replace("BarcodeFormat.", "")

            # Si ya encontramos al menos un código en la orientación original, evitar trabajo extra.
            if encontrados and angulo == 0:
                break

        return list(encontrados.items())

    def _ejecutar_ocr(self, gris: np.ndarray) -> str:
        """Ejecuta Tesseract OCR con degradación elegante si el binario no está disponible."""
        if self._tesseract_cmd and Path(self._tesseract_cmd).is_file():
            pytesseract.pytesseract.tesseract_cmd = self._tesseract_cmd

        preparada = self._preprocesador.preparar_para_ocr(gris)
        config_ocr = "--oem 3 --psm 6 -c load_system_dawg=0 -c load_freq_dawg=0"
        try:
            return pytesseract.image_to_string(
                preparada,
                lang="eng+spa",
                config=config_ocr,
            )
        except pytesseract.TesseractError:
            try:
                return pytesseract.image_to_string(
                    preparada,
                    lang="eng",
                    config=config_ocr,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("No se pudo ejecutar OCR con Tesseract: %s", exc)
                return ""
        except Exception as exc:  # noqa: BLE001
            logger.warning("Tesseract OCR no disponible en el entorno: %s", exc)
            return ""

    def extraer(self, contenido_imagen: bytes, nombre_archivo: str) -> ResultadoExtraccion:
        """Analiza la fotografía combinando códigos de barras y OCR local."""
        _ = nombre_archivo
        gris = self._preprocesador.cargar_matriz_gris(contenido_imagen)
        codigos_barras = self._leer_codigos_barras(gris)
        texto_ocr = self._ejecutar_ocr(gris)
        return self._parser.parsear(codigos_barras=codigos_barras, texto_ocr=texto_ocr)
