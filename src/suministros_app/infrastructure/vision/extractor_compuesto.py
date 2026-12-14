"""Extractor compuesto (Strategy) que orquesta el motor local y futuro respaldo IA."""

from __future__ import annotations

from suministros_app.domain.entities import ResultadoExtraccion
from suministros_app.domain.ports import IExtractorSuministro


class ExtractorCompuestoSuministro:
    """Implementa `IExtractorSuministro` delegando primero en el motor local.

    Preparado para conectar un adaptador opcional de IA Visión en Fase 2
    sin modificar los casos de uso ni la capa de presentación.
    """

    def __init__(
        self,
        extractor_local: IExtractorSuministro,
        extractor_ia: IExtractorSuministro | None = None,
        umbral_confianza_ia: float = 0.70,
    ) -> None:
        self._extractor_local = extractor_local
        self._extractor_ia = extractor_ia
        self._umbral_confianza_ia = umbral_confianza_ia

    def extraer(self, contenido_imagen: bytes, nombre_archivo: str) -> ResultadoExtraccion:
        """Ejecuta el extractor local y opcionalmente recurre al respaldo IA si está activo."""
        resultado_local = self._extractor_local.extraer(contenido_imagen, nombre_archivo)

        if (
            self._extractor_ia is not None
            and (
                resultado_local.serial_principal is None
                or resultado_local.confianza < self._umbral_confianza_ia
            )
        ):
            resultado_ia = self._extractor_ia.extraer(contenido_imagen, nombre_archivo)
            if (
                resultado_ia.serial_principal is not None
                and resultado_ia.confianza > resultado_local.confianza
            ):
                return resultado_ia

        return resultado_local
