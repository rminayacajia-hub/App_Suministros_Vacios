"""Pruebas unitarias para `AdaptadorExcelOpenpyxlXlsx` sobre réplica de hoja `SP`."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from suministros_app.domain.entities import SolicitudRegistro, TipoSuministro
from suministros_app.domain.exceptions import EstructuraExcelInvalidaError, SerialDuplicadoError
from suministros_app.infrastructure.excel.adaptador_openpyxl import (
    FORMATO_FECHA_HVQ,
    AdaptadorExcelOpenpyxlXlsx,
)


class TestAdaptadorOpenpyxl:
    """Valida lectura, registro en fila libre, bloqueo de duplicados y expansión de tabla."""

    def test_registra_en_primera_fila_vacia_preservando_b_a_g(
        self,
        plantilla_xlsx: Path,
    ) -> None:
        adaptador = AdaptadorExcelOpenpyxlXlsx()
        solicitud = SolicitudRegistro(
            archivo=plantilla_xlsx.name,
            serial="CAD2411998877",
            tipo_producto=TipoSuministro.TONER,
            pn="78C4UK0",
            cantidad=1,
        )

        resultado = adaptador.registrar_suministro(plantilla_xlsx, solicitud)

        assert resultado.fila_escrita == 9
        assert resultado.fila_creada is False
        assert resultado.fila_total == 17
        assert resultado.suma_total == 1

        wb = load_workbook(plantilla_xlsx, data_only=False)
        try:
            ws = wb["SP"]
            # Verifica regla de fecha en B9 y preservación exacta de C9:G9.
            valor_b9 = ws.cell(row=9, column=2).value
            fecha_b9 = valor_b9.date() if isinstance(valor_b9, datetime) else valor_b9
            assert fecha_b9 == date.today()
            assert ws.cell(row=9, column=2).number_format == FORMATO_FECHA_HVQ
            assert [ws.cell(row=9, column=col).value for col in range(3, 8)] == [
                "SP-10045",
                "Juan Pérez",
                "0991234567",
                "Av. Principal 123",
                "Quito",
            ]
            # Verifica escritura y formato texto '@' en SERIAL y PN.
            assert ws.cell(row=9, column=8).value == "CAD2411998877"
            assert ws.cell(row=9, column=8).number_format == "@"
            assert ws.cell(row=9, column=9).value == "Tóner"
            assert ws.cell(row=9, column=10).value == "78C4UK0"
            assert ws.cell(row=9, column=10).number_format == "@"
            assert ws.cell(row=9, column=11).value == 1
            assert ws.cell(row=17, column=11).value == "=SUM(K9:K16)"
        finally:
            wb.close()

    def test_bloquea_serial_duplicado_y_permite_override(self, plantilla_xlsx: Path) -> None:
        adaptador = AdaptadorExcelOpenpyxlXlsx()
        solicitud_inicial = SolicitudRegistro(
            archivo=plantilla_xlsx.name,
            serial="CAD-DUP-0001",
            tipo_producto=TipoSuministro.TONER,
            pn="50F4U00",
            cantidad=1,
        )
        adaptador.registrar_suministro(plantilla_xlsx, solicitud_inicial)

        # Segundo intento sin override debe lanzar SerialDuplicadoError apuntando a fila 9.
        with pytest.raises(SerialDuplicadoError) as exc_info:
            adaptador.registrar_suministro(plantilla_xlsx, solicitud_inicial)
        assert exc_info.value.serial == "CAD-DUP-0001"
        assert exc_info.value.fila_existente == 9

        # Override explícito permite escribir en la siguiente fila libre (10).
        solicitud_override = SolicitudRegistro(
            archivo=plantilla_xlsx.name,
            serial="CAD-DUP-0001",
            tipo_producto=TipoSuministro.TONER,
            pn="50F4U00",
            cantidad=1,
            permitir_duplicado=True,
        )
        res_override = adaptador.registrar_suministro(plantilla_xlsx, solicitud_override)
        assert res_override.fila_escrita == 10
        assert res_override.fila_creada is False
        assert res_override.suma_total == 2

    def test_llenado_8_filas_y_registro_9_inserta_fila_clona_estilos_y_actualiza_sum(
        self,
        plantilla_xlsx: Path,
    ) -> None:
        adaptador = AdaptadorExcelOpenpyxlXlsx()

        # Llenar las 8 filas existentes (9..16).
        for idx in range(1, 9):
            res = adaptador.registrar_suministro(
                plantilla_xlsx,
                SolicitudRegistro(
                    archivo=plantilla_xlsx.name,
                    serial=f"CAD2026000{idx}",
                    tipo_producto=TipoSuministro.TONER,
                    pn="78C4UK0",
                    cantidad=1,
                ),
            )
            assert res.fila_escrita == 8 + idx
            assert res.fila_creada is False
            assert res.fila_total == 17

        # Registro #9 debe insertar fila 17, desplazar totales a fila 18 y actualizar fórmula.
        res_noveno = adaptador.registrar_suministro(
            plantilla_xlsx,
            SolicitudRegistro(
                archivo=plantilla_xlsx.name,
                serial="CAD20260009",
                tipo_producto=TipoSuministro.FUSOR,
                pn="56F4U00",
                cantidad=1,
            ),
        )

        assert res_noveno.fila_escrita == 17
        assert res_noveno.fila_creada is True
        assert res_noveno.fila_total == 18
        assert res_noveno.suma_total == 9

        wb = load_workbook(plantilla_xlsx, data_only=False)
        try:
            ws = wb["SP"]
            # Valores fijos B17:G17 clonados desde B16:G16.
            valores_16 = [ws.cell(row=16, column=c).value for c in range(2, 8)]
            valores_17 = [ws.cell(row=17, column=c).value for c in range(2, 8)]
            assert valores_17 == valores_16

            # Estilos B17:K17 clonados (bordes, fuente, relleno, alineación) y altura de fila.
            assert ws.row_dimensions[17].height == ws.row_dimensions[16].height
            for col in range(2, 12):
                c16 = ws.cell(row=16, column=col)
                c17 = ws.cell(row=17, column=col)
                assert c17.border.left.style == c16.border.left.style == "thin"
                assert c17.border.bottom.style == c16.border.bottom.style == "thin"
                assert c17.font.name == c16.font.name
                assert c17.fill.fill_type == c16.fill.fill_type == "solid"
                assert c17.alignment.horizontal == c16.alignment.horizontal

            # Datos del noveno registro en H17:K17.
            assert ws.cell(row=17, column=8).value == "CAD20260009"
            assert ws.cell(row=17, column=9).value == "Fusor"
            assert ws.cell(row=17, column=10).value == "56F4U00"
            assert ws.cell(row=17, column=11).value == 1

            # Fila de totales desplazada a 18 con fórmula exacta =SUM(K9:K17).
            assert ws.cell(row=18, column=11).value == "=SUM(K9:K17)"
        finally:
            wb.close()

    def test_error_si_falta_hoja_sp_o_formula_totales(self, tmp_path: Path) -> None:
        adaptador = AdaptadorExcelOpenpyxlXlsx()

        sin_sp = tmp_path / "sin_sp.xlsx"
        wb = Workbook()
        wb.active.title = "OtraHoja"
        wb.save(sin_sp)
        wb.close()

        with pytest.raises(EstructuraExcelInvalidaError, match="SP"):
            adaptador.leer_estado_sp(sin_sp)

        sin_sum = tmp_path / "sin_sum.xlsx"
        wb2 = Workbook()
        wb2.active.title = "SP"
        wb2.active.cell(row=9, column=8, value="CAD123456")
        wb2.save(sin_sum)
        wb2.close()

        with pytest.raises(EstructuraExcelInvalidaError, match="=SUM"):
            adaptador.leer_estado_sp(sin_sum)

    def test_regla_fecha_columna_b_actualiza_anterior_y_conserva_hoy(
        self,
        plantilla_xlsx: Path,
    ) -> None:
        hoy = date.today()
        fecha_anterior = date(2025, 11, 24)

        # Preparar B9 con fecha anterior y B10 con fecha de hoy y formato personalizado.
        wb = load_workbook(plantilla_xlsx, data_only=False)
        try:
            ws = wb["SP"]
            ws.cell(row=9, column=2).value = fecha_anterior
            ws.cell(row=9, column=2).number_format = "yyyy-mm-dd"
            ws.cell(row=10, column=2).value = hoy
            ws.cell(row=10, column=2).number_format = "dd/mm/yyyy"
            wb.save(plantilla_xlsx)
        finally:
            wb.close()

        adaptador = AdaptadorExcelOpenpyxlXlsx()
        adaptador.registrar_suministro(
            plantilla_xlsx,
            SolicitudRegistro(archivo=plantilla_xlsx.name, serial="CAD-FECHA-01", cantidad=1),
        )
        adaptador.registrar_suministro(
            plantilla_xlsx,
            SolicitudRegistro(archivo=plantilla_xlsx.name, serial="CAD-FECHA-02", cantidad=1),
        )

        wb_res = load_workbook(plantilla_xlsx, data_only=False)
        try:
            ws_res = wb_res["SP"]
            b9 = ws_res.cell(row=9, column=2)
            b10 = ws_res.cell(row=10, column=2)
            fecha_b9 = b9.value.date() if isinstance(b9.value, datetime) else b9.value
            fecha_b10 = b10.value.date() if isinstance(b10.value, datetime) else b10.value

            assert fecha_b9 == hoy
            assert b9.number_format == FORMATO_FECHA_HVQ

            assert fecha_b10 == hoy
            assert b10.number_format == "dd/mm/yyyy"
        finally:
            wb_res.close()

    def test_registrar_lote_50_suministros_expande_tabla_y_omite_duplicados(
        self,
        plantilla_xlsx: Path,
    ) -> None:
        adaptador = AdaptadorExcelOpenpyxlXlsx()

        solicitudes = [
            SolicitudRegistro(
                archivo=plantilla_xlsx.name,
                serial=f"CAB2026{idx:05d}",
                tipo_producto=TipoSuministro.TONER,
                pn="78C4UK0",
                cantidad=1,
            )
            for idx in range(1, 51)
        ]
        # Añadir 2 duplicados internos dentro del mismo lote.
        solicitudes.append(
            SolicitudRegistro(
                archivo=plantilla_xlsx.name,
                serial="CAB202600001",
                tipo_producto=TipoSuministro.TONER,
                pn="78C4UK0",
                cantidad=1,
            )
        )
        solicitudes.append(
            SolicitudRegistro(
                archivo=plantilla_xlsx.name,
                serial="CAB202600050",
                tipo_producto=TipoSuministro.TONER,
                pn="78C4UK0",
                cantidad=1,
            )
        )

        resultado = adaptador.registrar_lote(plantilla_xlsx, solicitudes)

        assert resultado.total_recibidos == 52
        assert resultado.total_registrados == 50
        assert resultado.total_duplicados == 2
        assert resultado.total_errores == 0
        assert resultado.filas_nuevas_creadas == 42
        assert resultado.fila_total == 59
        assert resultado.suma_total == 50

        estados_dup = [it for it in resultado.items if it.estado == "duplicado"]
        assert len(estados_dup) == 2
        assert estados_dup[0].fila_existente == 9
        assert estados_dup[1].fila_existente == 58

        wb = load_workbook(plantilla_xlsx, data_only=False)
        try:
            ws = wb["SP"]
            assert ws.cell(row=59, column=11).value == "=SUM(K9:K58)"
            assert ws.cell(row=58, column=8).value == "CAB202600050"
            assert ws.cell(row=58, column=11).value == 1

            # Verificar clonación de valores B:G y bordes en la fila 58.
            valor_b58 = ws.cell(row=58, column=2).value
            fecha_b58 = valor_b58.date() if isinstance(valor_b58, datetime) else valor_b58
            assert fecha_b58 == date.today()
            assert [ws.cell(row=58, column=c).value for c in range(3, 8)] == [
                "SP-10045",
                "Juan Pérez",
                "0991234567",
                "Av. Principal 123",
                "Quito",
            ]
            for col in range(2, 12):
                assert ws.cell(row=58, column=col).border.left.style == "thin"
                assert ws.cell(row=58, column=col).border.bottom.style == "thin"
        finally:
            wb.close()

    def test_limpiar_hoja_sp_restaura_8_filas_base_y_formula_sum(
        self,
        plantilla_xlsx: Path,
    ) -> None:
        adaptador = AdaptadorExcelOpenpyxlXlsx()

        # Registrar 10 suministros expandiendo la tabla (filas 9..18, total en fila 19).
        solicitudes = [
            SolicitudRegistro(
                archivo=plantilla_xlsx.name,
                serial=f"CAB-CLN-{idx:04d}",
                tipo_producto=TipoSuministro.TONER,
                pn="78C4UK0",
                cantidad=1,
            )
            for idx in range(1, 11)
        ]
        res_lote = adaptador.registrar_lote(plantilla_xlsx, solicitudes)
        assert res_lote.total_registrados == 10
        assert res_lote.fila_total == 19

        # Limpiar la hoja SP y verificar restauración a 8 filas base (9..16) + total en 17.
        estado = adaptador.limpiar_hoja_sp(plantilla_xlsx)

        assert estado.fila_total == 17
        assert estado.filas_ocupadas == 0
        assert estado.filas_libres == 8
        assert estado.suma_total == 0
        assert len(estado.filas) == 8

        wb = load_workbook(plantilla_xlsx, data_only=False)
        try:
            ws = wb["SP"]
            assert ws.cell(row=17, column=11).value == "=SUM(K9:K16)"
            for fila in range(9, 17):
                # B9:G16 intactos (fecha presente en B y datos base en C:G).
                assert ws.cell(row=fila, column=2).value is not None
                assert [ws.cell(row=fila, column=c).value for c in range(3, 8)] == [
                    "SP-10045",
                    "Juan Pérez",
                    "0991234567",
                    "Av. Principal 123",
                    "Quito",
                ]
                # H9:K16 completamente vacías.
                for col in range(8, 12):
                    assert ws.cell(row=fila, column=col).value is None
        finally:
            wb.close()
