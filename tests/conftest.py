"""Fixtures y utilidades compartidas para las pruebas aisladas."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from PIL import Image, ImageDraw, ImageFont


def crear_plantilla_xlsx_sp(ruta_destino: Path, cantidad_filas: int = 8) -> Path:
    """Crea una réplica `.xlsx` de la hoja `SP` (encabezados fila 8, filas 9..16, total fila 17)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "SP"

    encabezados = [
        "FECHA",
        "SP",
        "CONTACTO",
        "TELEFONO",
        "DIRECCION",
        "CIUDAD",
        "SERIAL",
        "TIPO PRODUCTO",
        "PN",
        "CANT",
    ]
    borde_fino = Side(border_style="thin", color="000000")
    borde_celda = Border(left=borde_fino, right=borde_fino, top=borde_fino, bottom=borde_fino)
    fuente_encabezado = Font(name="Calibri", size=11, bold=True)
    fuente_datos = Font(name="Calibri", size=10, bold=False)
    relleno_datos = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
    alineacion_centro = Alignment(horizontal="center", vertical="center")

    for idx, titulo in enumerate(encabezados, start=2):
        celda = ws.cell(row=8, column=idx, value=titulo)
        celda.font = fuente_encabezado
        celda.border = borde_celda
        celda.alignment = alineacion_centro

    fila_inicio = 9
    fila_fin = fila_inicio + cantidad_filas - 1
    for fila in range(fila_inicio, fila_fin + 1):
        ws.row_dimensions[fila].height = 22.5
        datos_fijos = (
            "2026-11-24",
            "SP-10045",
            "Juan Pérez",
            "0991234567",
            "Av. Principal 123",
            "Quito",
        )
        for offset, valor in enumerate(datos_fijos):
            celda = ws.cell(row=fila, column=2 + offset, value=valor)
            celda.font = fuente_datos
            celda.border = borde_celda
            celda.fill = relleno_datos
            celda.alignment = alineacion_centro

        for col in range(8, 12):
            celda = ws.cell(row=fila, column=col, value=None)
            celda.font = fuente_datos
            celda.border = borde_celda
            celda.fill = relleno_datos
            celda.alignment = alineacion_centro

    fila_total = fila_fin + 1
    ws.cell(row=fila_total, column=10, value="TOTAL").font = fuente_encabezado
    celda_total = ws.cell(
        row=fila_total,
        column=11,
        value=f"=SUM(K{fila_inicio}:K{fila_fin})",
    )
    celda_total.font = fuente_encabezado
    celda_total.border = borde_celda

    wb.save(ruta_destino)
    wb.close()
    return ruta_destino


def generar_imagen_etiqueta_bytes(
    lineas: list[str],
    formato: str = "PNG",
    ancho: int = 1200,
    alto: int = 420,
) -> bytes:
    """Genera una imagen sintética nítida con texto de etiqueta usando Pillow."""
    imagen = Image.new("RGB", (ancho, alto), color=(255, 255, 255))
    dibujo = ImageDraw.Draw(imagen)

    fuente: ImageFont.FreeTypeFont | ImageFont.ImageFont
    for nombre_fuente in ("consola.ttf", "cour.ttf", "arial.ttf"):
        try:
            fuente = ImageFont.truetype(nombre_fuente, size=52)
            break
        except OSError:
            continue
    else:
        fuente = ImageFont.load_default(size=40)

    y = 50
    for linea in lineas:
        dibujo.text((60, y), linea, fill=(0, 0, 0), font=fuente)
        y += 95

    buffer = BytesIO()
    imagen.save(buffer, format=formato)
    return buffer.getvalue()


@pytest.fixture
def plantilla_xlsx(tmp_path: Path) -> Path:
    """Fixture que crea una plantilla `.xlsx` aislada en `tmp_path`."""
    return crear_plantilla_xlsx_sp(tmp_path / "Suministros_Vacios_Test.xlsx")
