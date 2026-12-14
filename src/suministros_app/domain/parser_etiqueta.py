"""Parser heurístico puro para etiquetas de suministros (tóner, unidad de imagen, fusor)."""

from __future__ import annotations

import re
import unicodedata

from suministros_app.domain.catalogo_pn import inferir_tipo_desde_pn
from suministros_app.domain.entities import (
    CandidatoSerial,
    ResultadoExtraccion,
    TipoSuministro,
)
from suministros_app.domain.sanitizador import (
    PATRON_IDENTIFICADOR_SEGURO,
    es_valor_formula_peligrosa,
)

# Patrón ANSI MH10.8.2 `(S)` usado en etiquetas Lexmark (ej. `(S)CAB250972E8E`).
PATRON_SERIAL_ANSI_OCR = re.compile(
    r"\(S\)\s*([A-Z0-9][A-Z0-9\-_/.]{5,31})",
    re.IGNORECASE,
)

# Patrón de barcode con Data Identifier ANSI `S` + serial Lexmark (ej. `SCAB250972E8E`).
PATRON_BARCODE_DI_LEXMARK = re.compile(r"^S(CA[A-Z0-9]{8,14})$")

# Patrones explícitos de número de serie en etiquetas (ej. S/N: ABC123456, Serial No. XYZ98765).
PATRONES_SERIAL_OCR: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:S\s*/\s*N|SN|SERIAL(?:\s*(?:NO|NUM|NUMBER|#))?|SER\.?\s*NO\.?)"
        r"\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-_/.]{4,31})",
        re.IGNORECASE,
    ),
)

# Patrones explícitos de Part Number en etiquetas.
PATRONES_PN_OCR: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:P\s*/\s*N|PN|PART(?:\s*(?:NO|NUM|NUMBER|#))?|REF\.?)"
        r"\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-_/.]{3,23})",
        re.IGNORECASE,
    ),
)

# Patrón característico de Part Numbers de Lexmark (ej. 78C4UK0, 50F4U00, 56F4U00),
# tolerando confusión OCR O/0 en posiciones numéricas.
PATRON_PN_LEXMARK = re.compile(r"\b([0-9O]{2}[A-Z][0-9O][A-Z0-9]{2}[0O])\b")
PATRON_PN_LEXMARK_OCR = re.compile(r"^[0-9O]{2}[A-Z][0-9O][A-Z0-9]{2}[0O]$")

# Palabras comunes que no deben confundirse con seriales ni PNs.
PALABRAS_DESCARTADAS: frozenset[str] = frozenset(
    {
        "LEXMARK",
        "TONER",
        "CARTRIDGE",
        "IMAGING",
        "FUSER",
        "RETURN",
        "PROGRAM",
        "SERIAL",
        "NUMBER",
        "CHINA",
        "MEXICO",
        "JAPAN",
        "BLACK",
        "CYAN",
        "MAGENTA",
        "YELLOW",
        "UNISON",
    }
)

PALABRAS_CLAVE_TIPO: tuple[tuple[TipoSuministro, tuple[str, ...]], ...] = (
    (
        TipoSuministro.FUSOR,
        ("fuser", "fusor", "fusing unit", "unidad fusora", "maintenance kit", "kit fusor"),
    ),
    (
        TipoSuministro.UNIDAD_IMAGEN,
        (
            "imaging unit",
            "unidad de imagen",
            "photoconductor",
            "fotoconductor",
            "drum unit",
            "drum",
            "tambor",
            "imagen",
        ),
    ),
    (
        TipoSuministro.TONER,
        (
            "toner",
            "cartridge",
            "cartucho",
            "unison",
            "return program",
            "high yield",
            "extra high yield",
        ),
    ),
)


def _normalizar_para_busqueda(texto: str) -> str:
    """Elimina acentos y pasa a minúsculas para coincidencia robusta de palabras clave."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    sin_acentos = "".join(ch for ch in descompuesto if not unicodedata.combining(ch))
    return sin_acentos.lower()


def _limpiar_token(token: str) -> str | None:
    """Limpia y valida un candidato alfanumérico extraído de código de barras u OCR."""
    limpio = token.strip().strip(":;,.()[]{}").upper()
    if len(limpio) < 5 or len(limpio) > 40:
        return None
    if limpio in PALABRAS_DESCARTADAS:
        return None
    if es_valor_formula_peligrosa(limpio):
        return None
    if not PATRON_IDENTIFICADOR_SEGURO.fullmatch(limpio):
        return None
    # Un serial real normalmente contiene al menos un dígito.
    if not any(ch.isdigit() for ch in limpio):
        return None
    return limpio


def _es_posible_pn_lexmark(valor: str) -> bool:
    """Indica si un código cumple exactamente el patrón típico de PN Lexmark (7 caracteres)."""
    return bool(re.fullmatch(r"[0-9]{2}[A-Z][0-9A-Z]{4}", valor))


def _normalizar_pn_lexmark_ocr(valor: str) -> str:
    """Corrige confusiones OCR `O -> 0` en posiciones numéricas de PN Lexmark de 7 caracteres."""
    if not PATRON_PN_LEXMARK_OCR.fullmatch(valor):
        return valor
    caracteres = list(valor)
    for indice in (0, 1, 3, 5, 6):
        if caracteres[indice] == "O":
            caracteres[indice] = "0"
    return "".join(caracteres)


class ParserEtiquetaSuministro:
    """Extrae `SERIAL`, `PN` y `TipoSuministro` cruzando códigos de barras y texto OCR."""

    def inferir_tipo_suministro(self, texto_ocr: str) -> TipoSuministro | None:
        """Infiera el tipo de suministro buscando palabras clave en el texto OCR."""
        if not texto_ocr:
            return None
        normalizado = _normalizar_para_busqueda(texto_ocr)
        for tipo, palabras in PALABRAS_CLAVE_TIPO:
            if any(palabra in normalizado for palabra in palabras):
                return tipo
        return None

    def extraer_pn(self, codigos_barras: list[tuple[str, str]], texto_ocr: str) -> str | None:
        """Identifica el Part Number (`PN`) prioritariamente por etiqueta explícita o patrón."""
        if texto_ocr:
            for patron in PATRONES_PN_OCR:
                coincidencia = patron.search(texto_ocr)
                if coincidencia:
                    candidato = _limpiar_token(coincidencia.group(1))
                    if candidato:
                        return _normalizar_pn_lexmark_ocr(candidato)

            coincidencia_lexmark = PATRON_PN_LEXMARK.search(texto_ocr.upper())
            if coincidencia_lexmark:
                candidato = _limpiar_token(coincidencia_lexmark.group(1))
                if candidato:
                    return _normalizar_pn_lexmark_ocr(candidato)

        for valor_crudo, _formato in codigos_barras:
            candidato = _limpiar_token(valor_crudo)
            if candidato and _es_posible_pn_lexmark(candidato):
                return candidato

        return None

    def parsear(
        self,
        codigos_barras: list[tuple[str, str]],
        texto_ocr: str = "",
    ) -> ResultadoExtraccion:
        """Combina resultados de códigos de barras y OCR para retornar un `ResultadoExtraccion`."""
        pn_sugerido = self.extraer_pn(codigos_barras, texto_ocr)
        tipo_sugerido = self.inferir_tipo_suministro(texto_ocr)
        if tipo_sugerido is None and pn_sugerido is not None:
            tipo_sugerido = inferir_tipo_desde_pn(pn_sugerido)

        candidatos_por_valor: dict[str, CandidatoSerial] = {}

        def registrar_candidato(
            valor_crudo: str,
            fuente: str,
            confianza: float,
            formato_codigo: str | None = None,
        ) -> None:
            limpio = _limpiar_token(valor_crudo)
            if not limpio:
                return

            confianza_ajustada = confianza
            # Si coincide exactamente con el PN detectado, bajar prioridad para no confundirlo.
            if pn_sugerido and limpio == pn_sugerido:
                confianza_ajustada = max(0.25, confianza - 0.50)

            confianza_acotada = round(min(1.0, max(0.0, confianza_ajustada)), 2)
            existente = candidatos_por_valor.get(limpio)
            if existente is None or confianza_acotada > existente.confianza:
                candidatos_por_valor[limpio] = CandidatoSerial(
                    valor=limpio,
                    fuente=fuente,
                    confianza=confianza_acotada,
                    formato_codigo=formato_codigo,
                )

        # 0. Pre-extraer seriales ANSI `(S)...` presentes en OCR para cruce con códigos de barras.
        seriales_ansi_ocr: list[str] = []
        if texto_ocr:
            for match in PATRON_SERIAL_ANSI_OCR.finditer(texto_ocr):
                candidato_ansi = _limpiar_token(match.group(1))
                if candidato_ansi and candidato_ansi not in seriales_ansi_ocr:
                    seriales_ansi_ocr.append(candidato_ansi)

        # 1. Procesar códigos de barras (fuente más fiable).
        for valor_crudo, formato in codigos_barras:
            formato_norm = formato.strip() or "Barcode"
            limpio_barcode = _limpiar_token(valor_crudo)

            # Si el código contiene prefijos como "S/N:..." o múltiples líneas, analizarlo también.
            if any(etiqueta in valor_crudo.upper() for etiqueta in ("S/N", "SN:", "SERIAL")):
                for patron in PATRONES_SERIAL_OCR:
                    for match in patron.finditer(valor_crudo):
                        registrar_candidato(match.group(1), "codigo_barras", 0.96, formato_norm)
            elif limpio_barcode and limpio_barcode.startswith("S") and (
                limpio_barcode[1:] in seriales_ansi_ocr
                or bool(PATRON_BARCODE_DI_LEXMARK.fullmatch(limpio_barcode))
            ):
                # Data Identifier ANSI `S` + serial (ej. SCAB250972E8E -> CAB250972E8E).
                registrar_candidato(limpio_barcode[1:], "codigo_barras", 0.98, formato_norm)
                registrar_candidato(limpio_barcode, "codigo_barras", 0.72, formato_norm)
            else:
                base_confianza = 0.94 if len(valor_crudo.strip()) >= 8 else 0.85
                registrar_candidato(valor_crudo, "codigo_barras", base_confianza, formato_norm)

        # 2. Procesar texto OCR con prefijos explícitos de serial (priorizando `(S)`).
        tiene_ocr_serial = bool(seriales_ansi_ocr)
        for serial_ansi in seriales_ansi_ocr:
            registrar_candidato(serial_ansi, "ocr", 0.86, None)

        if texto_ocr:
            for patron in PATRONES_SERIAL_OCR:
                for match in patron.finditer(texto_ocr):
                    tiene_ocr_serial = True
                    registrar_candidato(match.group(1), "ocr", 0.78, None)

            # Respaldo: si no hubo códigos de barras ni prefijo S/N, buscar tokens largos mixtos.
            if not candidatos_por_valor:
                tokens_largos = re.findall(r"\b([A-Z0-9][A-Z0-9\-]{7,24})\b", texto_ocr.upper())
                for token in tokens_largos:
                    if any(ch.isalpha() for ch in token) and any(ch.isdigit() for ch in token):
                        registrar_candidato(token, "ocr", 0.55, None)

        # Ordenar por confianza descendente y luego por longitud (seriales suelen ser más largos).
        candidatos_ordenados = sorted(
            candidatos_por_valor.values(),
            key=lambda c: (c.confianza, len(c.valor)),
            reverse=True,
        )

        # Si el mejor candidato es igual al PN y hay otro candidato fuerte, promover el segundo.
        serial_principal: str | None = None
        confianza_final = 0.0
        if candidatos_ordenados:
            elegido = candidatos_ordenados[0]
            serial_principal = elegido.valor
            confianza_final = elegido.confianza

        tiene_barcodes = any(c.fuente == "codigo_barras" for c in candidatos_ordenados)
        if tiene_barcodes and (tiene_ocr_serial or bool(texto_ocr.strip())):
            metodo = "codigo_barras+ocr"
        elif tiene_barcodes:
            metodo = "codigo_barras"
        elif candidatos_ordenados:
            metodo = "ocr"
        else:
            metodo = "ninguno"

        resumen_ocr = " ".join(texto_ocr.split())[:240]
        advertencia: str | None = None
        if serial_principal is None:
            advertencia = (
                "No se pudo detectar un número de serie legible en la fotografía. "
                "Puedes ingresarlo manualmente o subir una foto más nítida."
            )
        elif confianza_final < 0.70:
            advertencia = (
                "Confianza moderada en la lectura. Verifica el serial antes de registrar."
            )

        return ResultadoExtraccion(
            serial_principal=serial_principal,
            candidatos=candidatos_ordenados,
            tipo_sugerido=tipo_sugerido,
            pn_sugerido=pn_sugerido,
            metodo=metodo,
            confianza=confianza_final,
            texto_ocr_resumen=resumen_ocr,
            advertencia=advertencia,
        )
