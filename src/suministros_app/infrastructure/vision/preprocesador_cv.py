"""Preprocesamiento de fotografías de etiquetas con Pillow y OpenCV."""

from __future__ import annotations

from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageOps

from suministros_app.domain.exceptions import ImagenInvalidaError


class PreprocesadorImagenCV:
    """Corrige orientación EXIF y genera variantes optimizadas para barcodes y OCR."""

    def cargar_matriz_gris(self, contenido_imagen: bytes) -> np.ndarray:
        """Decodifica los bytes de la imagen, corrige EXIF y retorna matriz en escala de grises."""
        try:
            with Image.open(BytesIO(contenido_imagen)) as img:
                corregida = ImageOps.exif_transpose(img)
                rgb = corregida.convert("RGB")
                arreglo = np.array(rgb, dtype=np.uint8)
        except Exception as exc:  # noqa: BLE001
            raise ImagenInvalidaError("No se pudo abrir la imagen para preprocesamiento.") from exc

        return cv2.cvtColor(arreglo, cv2.COLOR_RGB2GRAY)

    def aplicar_clahe(self, gris: np.ndarray) -> np.ndarray:
        """Mejora el contraste local mediante ecualización adaptativa CLAHE."""
        clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
        return clahe.apply(gris)

    def binarizar(self, gris: np.ndarray) -> np.ndarray:
        """Aplica suavizado ligero y umbralización adaptativa para texto e impresiones."""
        suavizada = cv2.GaussianBlur(gris, (3, 3), 0)
        return cv2.adaptiveThreshold(
            suavizada,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            11,
        )

    def rotar(self, imagen: np.ndarray, angulo: int) -> np.ndarray:
        """Rota la imagen en múltiplos de 90 grados (`0`, `90`, `180`, `270`)."""
        if angulo == 90:
            return cv2.rotate(imagen, cv2.ROTATE_90_CLOCKWISE)
        if angulo == 180:
            return cv2.rotate(imagen, cv2.ROTATE_180)
        if angulo == 270:
            return cv2.rotate(imagen, cv2.ROTATE_90_COUNTERCLOCKWISE)
        return imagen

    def generar_variantes_barcode(self, gris: np.ndarray) -> list[tuple[int, np.ndarray]]:
        """Genera variantes (original, CLAHE, binarizada) en rotaciones 0/90/180/270."""
        clahe = self.aplicar_clahe(gris)
        binarizada = self.binarizar(clahe)

        variantes: list[tuple[int, np.ndarray]] = []
        for angulo in (0, 90, 180, 270):
            variantes.append((angulo, self.rotar(gris, angulo)))
            variantes.append((angulo, self.rotar(clahe, angulo)))
            if angulo in (0, 90):
                variantes.append((angulo, self.rotar(binarizada, angulo)))
        return variantes

    def preparar_para_ocr(self, gris: np.ndarray) -> np.ndarray:
        """Prepara una imagen con contraste mejorado y escala adecuada para Tesseract OCR."""
        alto, ancho = gris.shape[:2]
        procesada = gris
        if max(alto, ancho) < 1200:
            procesada = cv2.resize(
                procesada,
                None,
                fx=1.5,
                fy=1.5,
                interpolation=cv2.INTER_CUBIC,
            )
        clahe = self.aplicar_clahe(procesada)
        return self.binarizar(clahe)
