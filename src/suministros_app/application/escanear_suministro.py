"""Caso de uso: escanear fotografía de suministro para extraer su serial."""

from __future__ import annotations

from suministros_app.domain.entities import ResultadoExtraccion
from suministros_app.domain.ports import IExtractorSuministro, IValidadorImagen


class EscanearSuministroUseCase:
    """Valida la seguridad de la imagen y ejecuta el motor de extracción configurado."""

    def __init__(
        self,
        validador_imagen: IValidadorImagen,
        extractor: IExtractorSuministro,
    ) -> None:
        self._validador_imagen = validador_imagen
        self._extractor = extractor

    def ejecutar(self, contenido_imagen: bytes, nombre_archivo: str) -> ResultadoExtraccion:
        """Valida los bytes de la imagen y retorna el resultado de extracción."""
        self._validador_imagen.validar(contenido_imagen, nombre_archivo)
        return self._extractor.extraer(contenido_imagen, nombre_archivo)
