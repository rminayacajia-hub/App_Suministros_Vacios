"""Generador del archivo Excel diario oficial HVQ (`Suministros_Vacios_HVQ_DD-MM-YYYY.xlsx`)."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as OpenpyxlImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from PIL import Image as PilImage

from suministros_app.runtime_paths import resolver_recurso_interno

FORMATO_FECHA_HVQ = "[$-409]d-mmm-yy;@"

ENCABEZADOS_SP: tuple[str, ...] = (
    "FECHA DE SOLICITUD DE RECOLECCCION",
    "SP",
    "CONTACTO",
    "TELEFONO",
    "DIRECCION DONDE SE DEBEN RECOGER LAS PARTES",
    "CIUDAD",
    "SERIAL",
    "TIPO DE PRODUCTO",
    "PN",
    "CANT",
)

DATOS_BASE_DEFECTO: tuple[str, str, str, str, str] = (
    "Sitio / Cliente",
    "Contacto Responsable",
    "0000000000",
    "Dirección de recolección",
    "CIUDAD",
)

ANCHOS_COLUMNA_SP: dict[str, float] = {
    "A": 3.0,
    "B": 18.0,
    "C": 30.0,
    "D": 18.0,
    "E": 14.0,
    "F": 48.0,
    "G": 12.0,
    "H": 22.0,
    "I": 20.0,
    "J": 14.0,
    "K": 10.0,
}

MARCA_INICIO_PNG = b"\x89PNG\r\n\x1a\n"
MARCA_FIN_PNG = b"IEND\xaeB`\x82"
RUTA_LOGO_INTERNO = resolver_recurso_interno(
    "infrastructure", "excel", "assets", "logo_hvq.png"
)


def nombre_archivo_hoy(fecha: date | None = None) -> str:
    """Retorna el nombre oficial diario `Suministros_Vacios_HVQ_DD-MM-YYYY.xlsx`."""
    fecha_objetivo = fecha or date.today()
    return f"Suministros_Vacios_HVQ_{fecha_objetivo.strftime('%d-%m-%Y')}.xlsx"


def _extraer_logo_png_desde_xls(directorio_excel: Path) -> bytes | None:
    """Busca en solo lectura un logo PNG incrustado en los `.xls` de referencia de la carpeta."""
    if not directorio_excel.is_dir():
        return None

    for candidato in sorted(directorio_excel.glob("*.xls")):
        if candidato.name.startswith("~$") or not candidato.is_file():
            continue
        try:
            datos = candidato.read_bytes()
        except OSError:
            continue

        inicio = datos.find(MARCA_INICIO_PNG)
        if inicio == -1:
            continue
        fin = datos.find(MARCA_FIN_PNG, inicio)
        if fin == -1:
            continue

        crudo_png = datos[inicio : fin + len(MARCA_FIN_PNG)]
        try:
            with PilImage.open(BytesIO(crudo_png)) as img:
                img.verify()
            return crudo_png
        except Exception:  # noqa: BLE001
            continue

    return None


def _cargar_logo_png(directorio_excel: Path) -> bytes | None:
    """Carga el logo PNG desde el recurso interno o usa el `.xls` de referencia como fallback."""
    if RUTA_LOGO_INTERNO.is_file():
        try:
            datos_interno = RUTA_LOGO_INTERNO.read_bytes()
            with PilImage.open(BytesIO(datos_interno)) as img:
                img.verify()
            return datos_interno
        except Exception:  # noqa: BLE001
            pass

    return _extraer_logo_png_desde_xls(directorio_excel)


def asegurar_archivo_hoy(
    directorio_excel: Path,
    fecha: date | None = None,
    datos_base: tuple[str, str, str, str, str] | None = None,
) -> tuple[Path, bool]:
    """Asegura la existencia del archivo diario oficial sin sobrescribirlo si ya existe."""
    fecha_objetivo = fecha or date.today()
    valores_base = datos_base or DATOS_BASE_DEFECTO
    directorio_excel.mkdir(parents=True, exist_ok=True)
    ruta_destino = (directorio_excel / nombre_archivo_hoy(fecha_objetivo)).resolve()

    if ruta_destino.is_file():
        return ruta_destino, False

    wb = Workbook()
    ws = wb.active
    ws.title = "SP"
    ws.views.sheetView[0].showGridLines = True

    borde_fino = Side(border_style="thin", color="000000")
    borde_completo = Border(
        left=borde_fino,
        right=borde_fino,
        top=borde_fino,
        bottom=borde_fino,
    )

    fuente_titulo = Font(name="Calibri", size=12, bold=True, color="000000")
    fuente_encabezado = Font(name="Calibri", size=10, bold=True, color="000000")
    fuente_dato = Font(name="Calibri", size=10, bold=False, color="000000")
    fuente_total = Font(name="Calibri", size=10, bold=True, color="000000")
    fuente_leyenda = Font(name="Calibri", size=9, italic=True, color="333333")

    relleno_titulo = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    relleno_encabezado = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")
    relleno_total = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
    relleno_leyenda_parte = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    relleno_leyenda_sum = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")

    alineacion_centro = Alignment(horizontal="center", vertical="center", wrap_text=True)
    alineacion_izq = Alignment(horizontal="left", vertical="center", wrap_text=False)

    # 1. Logo cargado desde recurso interno (o extraído desde .xls como fallback).
    logo_bytes = _cargar_logo_png(directorio_excel)
    if logo_bytes is not None:
        try:
            imagen = OpenpyxlImage(BytesIO(logo_bytes))
            if imagen.width and imagen.height:
                factor = min(190 / imagen.width, 72 / imagen.height, 1.0)
                imagen.width = int(imagen.width * factor)
                imagen.height = int(imagen.height * factor)
            ws.add_image(imagen, "B1")
        except Exception:  # noqa: BLE001
            pass

    # 2. Leyendas de cabecera superior (I1, H2, I2).
    ws["I1"] = "Parte"
    ws["I1"].font = fuente_dato
    ws["I1"].fill = relleno_leyenda_parte
    ws["I1"].alignment = alineacion_centro
    ws["I1"].border = borde_completo

    ws["H2"] = "Sombrear de este color de manera intercalada si la direccion de recolecta cambia"
    ws["H2"].font = fuente_leyenda
    ws["H2"].alignment = Alignment(horizontal="right", vertical="center")

    ws["I2"] = "Suministro"
    ws["I2"].font = fuente_dato
    ws["I2"].fill = relleno_leyenda_sum
    ws["I2"].alignment = alineacion_centro
    ws["I2"].border = borde_completo

    # 3. Título combinado B6:K6.
    ws.merge_cells("B6:K6")
    ws["B6"] = "CONTROL RECOLECCION PARTES Y SUMINISTROS"
    ws["B6"].font = fuente_titulo
    ws["B6"].alignment = alineacion_centro
    ws["B6"].fill = relleno_titulo
    ws.row_dimensions[6].height = 24
    for col in range(2, 12):
        ws.cell(row=6, column=col).border = borde_completo
        ws.cell(row=6, column=col).fill = relleno_titulo

    # 4. Encabezados B8:K8.
    ws.row_dimensions[8].height = 28
    for offset, titulo in enumerate(ENCABEZADOS_SP):
        col = 2 + offset
        celda = ws.cell(row=8, column=col, value=titulo)
        celda.font = fuente_encabezado
        celda.fill = relleno_encabezado
        celda.alignment = alineacion_centro
        celda.border = borde_completo

    # 5. 8 filas iniciales (9..16) con fecha de hoy en B y datos base HVQ en C:G.
    for fila in range(9, 17):
        ws.row_dimensions[fila].height = 20

        celda_fecha = ws.cell(row=fila, column=2, value=fecha_objetivo)
        celda_fecha.number_format = FORMATO_FECHA_HVQ
        celda_fecha.font = fuente_dato
        celda_fecha.alignment = alineacion_centro
        celda_fecha.border = borde_completo

        for idx_base, valor_base in enumerate(valores_base):
            col = 3 + idx_base
            celda = ws.cell(row=fila, column=col, value=valor_base)
            celda.font = fuente_dato
            celda.alignment = alineacion_centro if col in (5, 7) else alineacion_izq
            celda.border = borde_completo
            if col == 5:
                celda.number_format = "@"

        for col in range(8, 12):
            celda = ws.cell(row=fila, column=col, value=None)
            celda.font = fuente_dato
            celda.border = borde_completo
            celda.alignment = alineacion_centro
            if col in (8, 10):
                celda.number_format = "@"

    # 6. Fila de totales en fila 17 (K17 =SUM(K9:K16)).
    ws.row_dimensions[17].height = 22
    celda_total = ws.cell(row=17, column=11, value="=SUM(K9:K16)")
    celda_total.font = fuente_total
    celda_total.fill = relleno_total
    celda_total.alignment = alineacion_centro
    celda_total.border = borde_completo

    # 7. Anchos de columna.
    for letra, ancho in ANCHOS_COLUMNA_SP.items():
        ws.column_dimensions[letra].width = ancho

    wb.save(ruta_destino)
    wb.close()
    return ruta_destino, True
