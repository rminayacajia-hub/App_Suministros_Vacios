"""Pruebas de integración para cabeceras OWASP, token efímero y endpoints `/api/v1/sistema/*`."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from suministros_app.config import Settings
from suministros_app.infrastructure.runtime.gestor_ciclo_vida import GestorCicloVidaServidor
from suministros_app.presentation.main import crear_app
from tests.conftest import crear_plantilla_xlsx_sp


def _crear_cliente_sistema(
    tmp_path: Path,
    *,
    habilitado: bool = True,
) -> tuple[TestClient, GestorCicloVidaServidor, MagicMock]:
    """Crea un `TestClient` aislado con `GestorCicloVidaServidor` instrumentado."""
    crear_plantilla_xlsx_sp(tmp_path / "Suministros_Sistema_Test.xlsx")
    on_apagar = MagicMock()
    gestor = GestorCicloVidaServidor(
        habilitado=habilitado,
        gracia_cierre_segundos=8.0,
        timeout_inactividad_segundos=20.0,
        retardo_apagado_inmediato_segundos=0.0,
        on_apagar=on_apagar,
    )
    cfg = Settings(
        excel_dir=str(tmp_path),
        max_backup_count=5,
        max_upload_mb=5,
    )
    app = crear_app(settings=cfg, gestor_ciclo_vida=gestor)
    return TestClient(app), gestor, on_apagar


class TestCabecerasSeguridadYHtmlSistema:
    """Valida cabeceras HTTP defensivas OWASP y metadatos de sesión en la vista HTML."""

    @pytest.mark.parametrize("ruta", ["/", "/api/v1/health"])
    def test_cabeceras_owasp_presentes_en_respuestas(self, tmp_path: Path, ruta: str) -> None:
        client, _, _ = _crear_cliente_sistema(tmp_path)

        resp = client.get(ruta)

        assert resp.status_code == 200
        assert resp.headers.get("x-content-type-options") == "nosniff"
        assert resp.headers.get("x-frame-options") == "DENY"
        assert resp.headers.get("referrer-policy") == "no-referrer"
        csp = resp.headers.get("content-security-policy", "")
        assert "default-src 'self'" in csp
        assert "img-src 'self' blob: data:" in csp

    def test_vista_principal_incluye_meta_token_y_boton_salir(self, tmp_path: Path) -> None:
        client, gestor, _ = _crear_cliente_sistema(tmp_path)

        resp = client.get("/")

        assert resp.status_code == 200
        html = resp.text
        assert '<meta name="app-session-token"' in html
        assert gestor.token_sesion in html
        assert 'data-testid="btn-salir-app"' in html


class TestEndpointsSistemaYSeguridad:
    """Valida autenticación por token, `Origin`, tamaño máximo y `sendBeacon` en `/sistema/*`."""

    def test_heartbeat_cerrando_json_y_text_plain_y_salir_con_token_valido(
        self,
        tmp_path: Path,
    ) -> None:
        client, gestor, on_apagar = _crear_cliente_sistema(tmp_path)
        token = gestor.token_sesion

        # 1. Heartbeat con JSON estándar
        resp_hb = client.post(
            "/api/v1/sistema/heartbeat",
            json={"client_id": "tab-alpha", "token": token},
        )
        assert resp_hb.status_code == 200
        body_hb = resp_hb.json()
        assert body_hb["estado"] == "ok"
        assert body_hb["clientes_activos"] == 1

        # 2. Cerrando con JSON estándar
        resp_cierre_json = client.post(
            "/api/v1/sistema/cerrando",
            json={"client_id": "tab-alpha", "token": token},
        )
        assert resp_cierre_json.status_code == 200
        assert resp_cierre_json.json()["clientes_activos"] == 0

        # 3. Cerrando con text/plain (formato nativo de navigator.sendBeacon)
        client.post(
            "/api/v1/sistema/heartbeat",
            json={"client_id": "tab-beta", "token": token},
        )
        payload_beacon = json.dumps({"client_id": "tab-beta", "token": token})
        resp_beacon = client.post(
            "/api/v1/sistema/cerrando",
            content=payload_beacon,
            headers={"Content-Type": "text/plain;charset=UTF-8"},
        )
        assert resp_beacon.status_code == 200
        assert resp_beacon.json()["clientes_activos"] == 0

        # 4. Salir dispara apagado inmediato
        resp_salir = client.post(
            "/api/v1/sistema/salir",
            json={"client_id": "tab-beta", "token": token},
        )
        assert resp_salir.status_code == 200
        body_salir = resp_salir.json()
        assert body_salir["estado"] == "ok"
        assert body_salir["apagado_solicitado"] is True
        on_apagar.assert_called_once()

    @pytest.mark.parametrize(
        "ruta",
        [
            "/api/v1/sistema/heartbeat",
            "/api/v1/sistema/cerrando",
            "/api/v1/sistema/salir",
        ],
    )
    def test_rechaza_sin_token_o_token_invalido_con_403(self, tmp_path: Path, ruta: str) -> None:
        client, _, on_apagar = _crear_cliente_sistema(tmp_path)

        resp_sin_token = client.post(ruta, json={"client_id": "tab-1"})
        assert resp_sin_token.status_code == 403

        resp_invalido = client.post(
            ruta,
            json={"client_id": "tab-1", "token": "token-falso-no-autorizado"},
        )
        assert resp_invalido.status_code == 403
        on_apagar.assert_not_called()

    @pytest.mark.parametrize(
        "ruta",
        [
            "/api/v1/sistema/heartbeat",
            "/api/v1/sistema/cerrando",
            "/api/v1/sistema/salir",
        ],
    )
    def test_rechaza_origin_externo_con_403(self, tmp_path: Path, ruta: str) -> None:
        client, gestor, on_apagar = _crear_cliente_sistema(tmp_path)

        resp = client.post(
            ruta,
            json={"client_id": "tab-1", "token": gestor.token_sesion},
            headers={"Origin": "https://evil.example"},
        )

        assert resp.status_code == 403
        on_apagar.assert_not_called()

    @pytest.mark.parametrize(
        "ruta",
        [
            "/api/v1/sistema/heartbeat",
            "/api/v1/sistema/cerrando",
            "/api/v1/sistema/salir",
        ],
    )
    def test_rechaza_payload_excesivo_mayor_a_1024_bytes(self, tmp_path: Path, ruta: str) -> None:
        client, gestor, on_apagar = _crear_cliente_sistema(tmp_path)
        payload_grande = json.dumps(
            {
                "client_id": "tab-1",
                "token": gestor.token_sesion,
                "relleno": "A" * 1500,
            }
        )

        resp = client.post(
            ruta,
            content=payload_grande,
            headers={"Content-Type": "application/json"},
        )

        assert resp.status_code in (400, 413, 422)
        on_apagar.assert_not_called()
