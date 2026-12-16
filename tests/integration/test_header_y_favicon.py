"""Pruebas de integración para el header operativo, versión dinámica y favicon SVG."""

from __future__ import annotations

import tomllib
from pathlib import Path

from fastapi.testclient import TestClient

import suministros_app
from suministros_app.config import Settings
from suministros_app.presentation.main import crear_app
from tests.conftest import crear_plantilla_xlsx_sp


def _obtener_version_pyproject() -> str:
    """Lee dinámicamente la versión declarada en `pyproject.toml`."""
    pyproject_path = Path(__file__).resolve().parents[2] / "pyproject.toml"
    return str(tomllib.loads(pyproject_path.read_text(encoding="utf-8"))["project"]["version"])


def _crear_cliente_aislado(tmp_path: Path) -> TestClient:
    """Crea un `TestClient` aislado apuntando a `tmp_path` sin tocar `Suministros_Vacios/`."""
    crear_plantilla_xlsx_sp(tmp_path / "Suministros_Header_Test.xlsx")
    cfg = Settings(
        excel_dir=str(tmp_path),
        max_backup_count=5,
        max_upload_mb=5,
    )
    app = crear_app(settings=cfg)
    return TestClient(app)


class TestHeaderYFavicon:
    """Valida rutas de favicon, versión en `/api/v1/health` y estructura del header en `/`."""

    def test_favicon_ico_retorna_svg(self, tmp_path: Path) -> None:
        client = _crear_cliente_aislado(tmp_path)

        resp = client.get("/favicon.ico")

        assert resp.status_code == 200
        assert "image/svg+xml" in resp.headers.get("content-type", "")
        assert "<svg" in resp.text

    def test_static_favicon_svg_disponible(self, tmp_path: Path) -> None:
        client = _crear_cliente_aislado(tmp_path)

        resp = client.get("/static/favicon.svg")

        assert resp.status_code == 200
        assert "<svg" in resp.text

    def test_health_devuelve_version_dinamica_paquete(self, tmp_path: Path) -> None:
        client = _crear_cliente_aislado(tmp_path)
        version_pyproject = _obtener_version_pyproject()

        resp = client.get("/api/v1/health")

        assert resp.status_code == 200
        body = resp.json()
        assert body["version"] == suministros_app.__version__
        assert body["version"] == version_pyproject

    def test_vista_principal_contiene_header_actualizado_y_panel_lector_intacto(
        self,
        tmp_path: Path,
    ) -> None:
        client = _crear_cliente_aislado(tmp_path)
        version_pyproject = _obtener_version_pyproject()

        resp = client.get("/")

        assert resp.status_code == 200
        html = resp.text
        assert f"v{suministros_app.__version__}" in html
        assert f"v{version_pyproject}" in html
        assert "Local · 100% Offline" in html
        assert (
            "Escaneo con pistola de código de barras o fotografías y registro automático en Excel"
            in html
        )
        assert 'data-testid="topbar-fecha"' in html
        assert 'data-testid="topbar-version"' in html
        assert '<link rel="icon"' in html
        assert 'id="panel-lector-hid"' in html
