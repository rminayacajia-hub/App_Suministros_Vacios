"""Pruebas unitarias con mocks COM para `AdaptadorExcelComXls`."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from suministros_app.domain.entities import SolicitudRegistro, TipoSuministro
from suministros_app.domain.exceptions import SerialDuplicadoError
from suministros_app.infrastructure.excel.adaptador_com_xls import (
    FORMATO_FECHA_HVQ,
    XL_DOWN,
    XL_PASTE_FORMATS,
    AdaptadorExcelComXls,
)


class _FakeCell:
    """Simula un objeto COM `Range` de celda individual."""

    def __init__(
        self,
        value: Any = None,
        formula: str = "",
        number_format: str = "General",
    ) -> None:
        self.Value = value
        self.Formula = formula
        self.NumberFormat = number_format


class _FakeRow:
    """Simula `ws.Rows(idx)` con soporte para `Insert` y `RowHeight`."""

    def __init__(self, ws: _FakeWorksheet, row_idx: int) -> None:
        self._ws = ws
        self._row_idx = row_idx

    @property
    def RowHeight(self) -> float:
        return self._ws.row_heights.get(self._row_idx, 20.0)

    @RowHeight.setter
    def RowHeight(self, height: float) -> None:
        self._ws.row_heights[self._row_idx] = height

    def Insert(self, Shift: int = XL_DOWN) -> None:  # noqa: N803
        self._ws.inserted_rows.append((self._row_idx, Shift))
        # Desplazar celdas y alturas desde row_idx hacia abajo.
        nuevas_celdas: dict[tuple[int, int], _FakeCell] = {}
        for (r, c), celda in self._ws.cells.items():
            nueva_r = r + 1 if r >= self._row_idx else r
            nuevas_celdas[(nueva_r, c)] = celda
        self._ws.cells = nuevas_celdas

        nuevas_alturas: dict[int, float] = {}
        for r, altura in self._ws.row_heights.items():
            nueva_r = r + 1 if r >= self._row_idx else r
            nuevas_alturas[nueva_r] = altura
        self._ws.row_heights = nuevas_alturas


class _FakeRange:
    """Simula `ws.Range(...)` para registrar `Copy` y `PasteSpecial`."""

    def __init__(self, ws: _FakeWorksheet, ref: str) -> None:
        self._ws = ws
        self._ref = ref

    def Copy(self) -> None:  # noqa: N802
        self._ws.copied_ranges.append(self._ref)

    def PasteSpecial(self, Paste: int = XL_PASTE_FORMATS) -> None:  # noqa: N802, N803
        self._ws.pasted_ranges.append((self._ref, Paste))


class _FakeWorksheet:
    """Simula la hoja `SP` de Excel COM en memoria."""

    def __init__(self, filas_llenas: bool = False) -> None:
        self.cells: dict[tuple[int, int], _FakeCell] = {}
        self.row_heights: dict[int, float] = {}
        self.inserted_rows: list[tuple[int, int]] = []
        self.copied_ranges: list[str] = []
        self.pasted_ranges: list[tuple[str, int]] = []

        self.UsedRange = MagicMock()
        self.UsedRange.Rows.Count = 17

        for fila in range(9, 17):
            self.row_heights[fila] = 22.5
            datos_fijos = ("2026-11-24", "SP-10045", "Contacto", "0999", "Dir", "Quito")
            for idx, val in enumerate(datos_fijos, start=2):
                self.cells[(fila, idx)] = _FakeCell(value=val)
            if filas_llenas:
                self.cells[(fila, 8)] = _FakeCell(value=f"SER-INIT-{fila}")
                self.cells[(fila, 9)] = _FakeCell(value="Tóner")
                self.cells[(fila, 10)] = _FakeCell(value="78C4UK0")
                self.cells[(fila, 11)] = _FakeCell(value=1)

        # Fila 17 con fórmula de totales.
        self.cells[(17, 11)] = _FakeCell(value=None, formula="=SUM(K9:K16)")

    def Cells(self, row: int, col: int) -> _FakeCell:  # noqa: N802
        clave = (row, col)
        if clave not in self.cells:
            self.cells[clave] = _FakeCell()
        return self.cells[clave]

    def Rows(self, idx: int) -> _FakeRow:  # noqa: N802
        return _FakeRow(self, idx)

    def Range(self, ref: str) -> _FakeRange:  # noqa: N802
        return _FakeRange(self, ref)


def _construir_entorno_com_mock(
    ws_sp: _FakeWorksheet,
) -> tuple[MagicMock, MagicMock, MagicMock, MagicMock]:
    """Construye mocks de `pythoncom`, `win32com.client`, `excel` y `wb`."""
    pythoncom_mock = MagicMock()
    win32_mock = MagicMock()
    excel_mock = MagicMock()
    wb_mock = MagicMock()

    hoja_pivot = MagicMock()
    pivot_tables = MagicMock()
    pivot_tables.Count = 1
    hoja_pivot.PivotTables.return_value = pivot_tables

    def _get_worksheet(nombre: str) -> Any:
        if nombre == "SP":
            return ws_sp
        if nombre == "Hoja1":
            return hoja_pivot
        raise KeyError(nombre)

    wb_mock.Worksheets.side_effect = _get_worksheet
    excel_mock.Workbooks.Open.return_value = wb_mock
    win32_mock.DispatchEx.return_value = excel_mock
    return pythoncom_mock, win32_mock, excel_mock, wb_mock


class TestAdaptadorExcelComXls:
    """Valida localización de totales, inserción, clonación de formato y cierre COM garantizado."""

    def test_insercion_clonacion_formato_y_actualizacion_formula_com(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        archivo_xls = tmp_path / "prueba_com.xls"
        archivo_xls.write_bytes(b"dummy-xls")

        ws_sp = _FakeWorksheet(filas_llenas=True)
        pythoncom_mock, win32_mock, excel_mock, wb_mock = _construir_entorno_com_mock(ws_sp)

        adaptador = AdaptadorExcelComXls(refrescar_pivot=True)
        monkeypatch.setattr(adaptador, "_importar_com", lambda: (pythoncom_mock, win32_mock))

        solicitud = SolicitudRegistro(
            archivo=archivo_xls.name,
            serial="CAD2411998877",
            tipo_producto=TipoSuministro.TONER,
            pn="78C4UK0",
            cantidad=1,
        )

        resultado = adaptador.registrar_suministro(archivo_xls, solicitud)

        assert resultado.fila_escrita == 17
        assert resultado.fila_creada is True
        assert resultado.fila_total == 18
        assert resultado.suma_total == 9

        # Verifica inserción en fila 17 y clonación de formato B16:K16 -> B17:K17.
        assert ws_sp.inserted_rows == [(17, XL_DOWN)]
        assert ws_sp.copied_ranges == ["B16:K16"]
        assert ws_sp.pasted_ranges == [("B17:K17", XL_PASTE_FORMATS)]
        assert ws_sp.row_heights[17] == 22.5

        # Verifica regla de fecha actual en B17, copia de C17:G17 y fórmula exacta en K18.
        valor_b17 = ws_sp.Cells(17, 2).Value
        fecha_b17 = valor_b17.date() if isinstance(valor_b17, datetime) else valor_b17
        assert fecha_b17 == date.today()
        assert ws_sp.Cells(17, 2).NumberFormat == FORMATO_FECHA_HVQ
        assert [ws_sp.Cells(17, c).Value for c in range(3, 8)] == [
            "SP-10045",
            "Contacto",
            "0999",
            "Dir",
            "Quito",
        ]
        assert ws_sp.Cells(17, 8).Value == "CAD2411998877"
        assert ws_sp.Cells(17, 8).NumberFormat == "@"
        assert ws_sp.Cells(17, 10).Value == "78C4UK0"
        assert ws_sp.Cells(17, 10).NumberFormat == "@"
        assert ws_sp.Cells(18, 11).Formula == "=SUM(K9:K17)"

        # Verifica guardado y cierre limpio de COM.
        wb_mock.Save.assert_called_once()
        wb_mock.Close.assert_called_once_with(SaveChanges=True)
        excel_mock.Quit.assert_called_once()
        pythoncom_mock.CoInitialize.assert_called_once()
        pythoncom_mock.CoUninitialize.assert_called_once()

    def test_cierre_com_garantizado_ante_excepcion_duplicado(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        archivo_xls = tmp_path / "duplicado_com.xls"
        archivo_xls.write_bytes(b"dummy-xls")

        ws_sp = _FakeWorksheet(filas_llenas=True)
        pythoncom_mock, win32_mock, excel_mock, wb_mock = _construir_entorno_com_mock(ws_sp)

        adaptador = AdaptadorExcelComXls(refrescar_pivot=False)
        monkeypatch.setattr(adaptador, "_importar_com", lambda: (pythoncom_mock, win32_mock))

        solicitud = SolicitudRegistro(
            archivo=archivo_xls.name,
            serial="SER-INIT-9",
            cantidad=1,
        )

        with pytest.raises(SerialDuplicadoError):
            adaptador.registrar_suministro(archivo_xls, solicitud)

        wb_mock.Save.assert_not_called()
        wb_mock.Close.assert_called_once_with(SaveChanges=False)
        excel_mock.Quit.assert_called_once()
        pythoncom_mock.CoUninitialize.assert_called_once()

    def test_cierre_com_garantizado_ante_error_inesperado_al_guardar(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        archivo_xls = tmp_path / "error_com.xls"
        archivo_xls.write_bytes(b"dummy-xls")

        ws_sp = _FakeWorksheet(filas_llenas=False)
        pythoncom_mock, win32_mock, excel_mock, wb_mock = _construir_entorno_com_mock(ws_sp)
        wb_mock.Save.side_effect = RuntimeError("Fallo simulado de escritura COM")

        adaptador = AdaptadorExcelComXls(refrescar_pivot=False)
        monkeypatch.setattr(adaptador, "_importar_com", lambda: (pythoncom_mock, win32_mock))

        solicitud = SolicitudRegistro(
            archivo=archivo_xls.name,
            serial="CAD-ERR-999",
            cantidad=1,
        )

        with pytest.raises(RuntimeError, match="Fallo simulado"):
            adaptador.registrar_suministro(archivo_xls, solicitud)

        wb_mock.Close.assert_called_once_with(SaveChanges=False)
        excel_mock.Quit.assert_called_once()
        pythoncom_mock.CoUninitialize.assert_called_once()
