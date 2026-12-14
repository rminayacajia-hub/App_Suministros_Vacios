"""Pruebas unitarias para el generador del archivo diario oficial HVQ."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from suministros_app.infrastructure.excel.generador_plantilla import (
    FORMATO_FECHA_HVQ,
    asegurar_archivo_hoy,
    nombre_archivo_hoy,
)


class TestGeneradorPlantillaHVQ:
    """Valida el nombrado diario y la creación idempotente de la plantilla `.xlsx`."""

    def test_nombre_archivo_hoy_formato_oficial(self) -> None:
        assert nombre_archivo_hoy(date(2026, 12, 14)) == "Suministros_Vacios_HVQ_14-12-2026.xlsx"
        assert nombre_archivo_hoy(date(2026, 1, 5)) == "Suministros_Vacios_HVQ_05-01-2026.xlsx"

        esperado_hoy = f"Suministros_Vacios_HVQ_{date.today().strftime('%d-%m-%Y')}.xlsx"
        assert nombre_archivo_hoy() == esperado_hoy

    def test_asegurar_archivo_hoy_crea_plantilla_valida_y_no_sobrescribe(
        self,
        tmp_path: Path,
    ) -> None:
        fecha_prueba = date(2026, 12, 14)
        datos_prueba = (
            "Sitio de Prueba (SP)",
            "Contacto Prueba",
            "0990000000",
            "Av. Principal 123",
            "QUITO",
        )
        ruta, creado = asegurar_archivo_hoy(
            tmp_path,
            fecha=fecha_prueba,
            datos_base=datos_prueba,
        )

        assert creado is True
        assert ruta.is_file()
        assert ruta.name == "Suministros_Vacios_HVQ_14-12-2026.xlsx"

        wb = load_workbook(ruta, data_only=False)
        try:
            assert "SP" in wb.sheetnames
            ws = wb["SP"]
            assert ws["B8"].value == "FECHA DE SOLICITUD DE RECOLECCCION"
            assert ws["H8"].value == "SERIAL"
            assert ws["K17"].value == "=SUM(K9:K16)"

            for fila in range(9, 17):
                celda_b = ws.cell(row=fila, column=2)
                valor_b = celda_b.value
                fecha_leida = valor_b.date() if hasattr(valor_b, "date") else valor_b
                assert fecha_leida == fecha_prueba
                assert celda_b.number_format == FORMATO_FECHA_HVQ
                assert ws.cell(row=fila, column=3).value == "Sitio de Prueba (SP)"
                assert ws.cell(row=fila, column=8).value is None

            # Modificar una celda para verificar que la segunda llamada NO sobrescribe.
            ws["H9"].value = "SERIAL-EXISTENTE-001"
            wb.save(ruta)
        finally:
            wb.close()

        ruta_segunda, creado_segunda = asegurar_archivo_hoy(tmp_path, fecha=fecha_prueba)
        assert creado_segunda is False
        assert ruta_segunda == ruta

        wb2 = load_workbook(ruta, data_only=False)
        try:
            assert wb2["SP"]["H9"].value == "SERIAL-EXISTENTE-001"
        finally:
            wb2.close()
