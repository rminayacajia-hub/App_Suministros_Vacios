"""Pruebas de integración de la API y vista web para el Modo Lector de Código de Barras (HID)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from suministros_app.config import Settings
from suministros_app.presentation.main import crear_app
from tests.conftest import crear_plantilla_xlsx_sp


def _crear_cliente_aislado(tmp_path: Path) -> TestClient:
    """Crea un `TestClient` aislado apuntando a `tmp_path` sin tocar `Suministros_Vacios/`."""
    crear_plantilla_xlsx_sp(tmp_path / "Suministros_Lector_HID_Test.xlsx")
    cfg = Settings(
        excel_dir=str(tmp_path),
        max_backup_count=5,
        max_upload_mb=5,
    )
    app = crear_app(settings=cfg)
    return TestClient(app)


class TestApiLectorHid:
    """Valida el endpoint `POST /api/v1/lector/interpretar` y la interfaz HTML del lector HID."""

    def test_interpretar_serial_lexmark_con_prefijo_y_crlf(self, tmp_path: Path) -> None:
        client = _crear_cliente_aislado(tmp_path)

        resp = client.post(
            "/api/v1/lector/interpretar",
            json={"lectura": "SCAB250972E8E\r\n", "modo_esperado": "serial"},
        )

        assert resp.status_code == 200
        body = resp.json()
        assert body["serial"] == "CAB250972E8E"
        assert body["prefijo_limpiado"] == "S"
        assert body["pn"] is None
        assert body["es_pn"] is False

    def test_interpretar_pn_con_prefijo_1p_e_inferencia_tipo(self, tmp_path: Path) -> None:
        client = _crear_cliente_aislado(tmp_path)

        resp = client.post(
            "/api/v1/lector/interpretar",
            json={"lectura": "1P56F4U00", "modo_esperado": "pn"},
        )

        assert resp.status_code == 200
        body = resp.json()
        assert body["pn"] == "56F4U00"
        assert body["prefijo_limpiado"] == "1P"
        assert body["tipo_sugerido"] == "Tóner"
        assert body["serial"] is None
        assert body["es_pn"] is True

    def test_interpretar_rechaza_formula_injection_con_400(self, tmp_path: Path) -> None:
        client = _crear_cliente_aislado(tmp_path)

        resp = client.post(
            "/api/v1/lector/interpretar",
            json={"lectura": "=SUM(A1)", "modo_esperado": "serial"},
        )

        assert resp.status_code == 400
        body = resp.json()
        assert body["codigo"] == "FORMULA_INYECTADA"

    def test_vista_principal_incluye_elementos_modo_lector_hid(self, tmp_path: Path) -> None:
        client = _crear_cliente_aislado(tmp_path)

        resp = client.get("/")

        assert resp.status_code == 200
        html = resp.text
        assert "tab-modo-lector" in html
        assert "panel-lector-hid" in html
        assert "input-lector-hid" in html
        assert "/static/lector_hid.js" in html
