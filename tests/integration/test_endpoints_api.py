"""Pruebas de integración de la API FastAPI usando `TestClient` y plantilla aislada."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from suministros_app.config import Settings
from suministros_app.infrastructure.excel.generador_plantilla import nombre_archivo_hoy
from suministros_app.presentation.main import crear_app
from tests.conftest import crear_plantilla_xlsx_sp, generar_imagen_etiqueta_bytes


def _crear_cliente_aislado(tmp_path: Path) -> tuple[TestClient, Path]:
    """Crea una instancia de `TestClient` apuntando a un directorio temporal con `.xlsx`."""
    archivo_xlsx = crear_plantilla_xlsx_sp(tmp_path / "Suministros_API_Test.xlsx")
    cfg = Settings(
        excel_dir=str(tmp_path),
        max_backup_count=5,
        max_upload_mb=5,
    )
    app = crear_app(settings=cfg)
    return TestClient(app), archivo_xlsx


class TestApiIntegracion:
    """Valida todos los endpoints `/api/v1/...` y manejo de códigos HTTP de negocio y seguridad."""

    def test_health_y_listado_archivos(self, tmp_path: Path) -> None:
        client, archivo_xlsx = _crear_cliente_aislado(tmp_path)

        resp_health = client.get("/api/v1/health")
        assert resp_health.status_code == 200
        body_health = resp_health.json()
        assert body_health["estado"] == "ok"
        assert body_health["modo_extraccion"] == "local"

        resp_archivos = client.get("/api/v1/archivos")
        assert resp_archivos.status_code == 200
        body_archivos = resp_archivos.json()
        assert body_archivos["total"] == 1
        assert body_archivos["archivos"] == [archivo_xlsx.name]

    def test_registros_y_bloqueo_path_traversal(self, tmp_path: Path) -> None:
        client, archivo_xlsx = _crear_cliente_aislado(tmp_path)

        resp = client.get("/api/v1/registros", params={"archivo": archivo_xlsx.name})
        assert resp.status_code == 200
        data = resp.json()
        assert data["archivo"] == archivo_xlsx.name
        assert data["filas_ocupadas"] == 0
        assert data["filas_libres"] == 8
        assert data["fila_total"] == 17
        assert data["suma_total"] == 0

        ruta_traversal = ".." + "/otro_archivo.xlsx"
        resp_traversal = client.get("/api/v1/registros", params={"archivo": ruta_traversal})
        assert resp_traversal.status_code == 400
        assert resp_traversal.json()["codigo"] == "RUTA_INVALIDA"

    def test_escanear_imagen_valida_y_rechazar_archivo_falso(self, tmp_path: Path) -> None:
        client, _ = _crear_cliente_aislado(tmp_path)

        imagen_png = generar_imagen_etiqueta_bytes(
            [
                "Toner Cartridge",
                "P/N: 78C4UK0",
                "S/N: CAD2411998877",
            ],
            formato="PNG",
        )
        resp_ok = client.post(
            "/api/v1/escanear",
            files={"archivo": ("etiqueta.png", imagen_png, "image/png")},
        )
        assert resp_ok.status_code == 200
        datos = resp_ok.json()
        assert datos["serial_principal"] == "CAD2411998877"
        assert datos["pn_sugerido"] == "78C4UK0"
        assert datos["tipo_sugerido"] == "Tóner"

        resp_falso = client.post(
            "/api/v1/escanear",
            files={"archivo": ("falso.jpg", b"no soy un jpeg valido", "image/jpeg")},
        )
        assert resp_falso.status_code == 400
        assert resp_falso.json()["codigo"] == "IMAGEN_INVALIDA"

    def test_registrar_200_duplicado_409_y_formula_injection_400(self, tmp_path: Path) -> None:
        client, archivo_xlsx = _crear_cliente_aislado(tmp_path)

        payload_valido = {
            "archivo": archivo_xlsx.name,
            "serial": "CAD2411998877",
            "tipo_producto": "Tóner",
            "pn": "78C4UK0",
            "cantidad": 1,
            "permitir_duplicado": False,
        }

        # 1. Registro inicial -> 200 OK y respaldo creado.
        resp_registro = client.post("/api/v1/registrar", json=payload_valido)
        assert resp_registro.status_code == 200
        data_reg = resp_registro.json()
        assert data_reg["fila_escrita"] == 9
        assert data_reg["fila_creada"] is False
        assert data_reg["suma_total"] == 1
        assert Path(data_reg["ruta_respaldo"]).is_file()
        assert len(data_reg["sha256_respaldo"]) == 64

        # 2. Registro duplicado sin override -> 409 Conflict.
        resp_dup = client.post("/api/v1/registrar", json=payload_valido)
        assert resp_dup.status_code == 409
        data_dup = resp_dup.json()
        assert data_dup["codigo"] == "SERIAL_DUPLICADO"
        assert data_dup["fila_existente"] == 9

        # 3. Override de duplicado -> 200 OK en fila 10.
        payload_override = {**payload_valido, "permitir_duplicado": True}
        resp_override = client.post("/api/v1/registrar", json=payload_override)
        assert resp_override.status_code == 200
        assert resp_override.json()["fila_escrita"] == 10
        assert resp_override.json()["suma_total"] == 2

        # 4. Intento de Excel Formula Injection en serial -> 400 Bad Request.
        payload_inyeccion_serial = {
            **payload_valido,
            "serial": "=" + "SUM(A1:A10)",
        }
        resp_inj_serial = client.post("/api/v1/registrar", json=payload_inyeccion_serial)
        assert resp_inj_serial.status_code in (400, 422)
        if resp_inj_serial.status_code == 400:
            assert resp_inj_serial.json()["codigo"] == "FORMULA_INYECTADA"

        # 5. Intento de Excel Formula Injection en PN -> 400 Bad Request.
        payload_inyeccion_pn = {
            **payload_valido,
            "serial": "CAD999888777",
            "pn": "+" + "SUM(A1:A5)",
        }
        resp_inj_pn = client.post("/api/v1/registrar", json=payload_inyeccion_pn)
        assert resp_inj_pn.status_code in (400, 422)
        if resp_inj_pn.status_code == 400:
            assert resp_inj_pn.json()["codigo"] == "FORMULA_INYECTADA"

    def test_catalogo_pn_y_crear_archivo_hoy(self, tmp_path: Path) -> None:
        client, _ = _crear_cliente_aislado(tmp_path)

        resp_cat = client.get("/api/v1/catalogo-pn")
        assert resp_cat.status_code == 200
        datos_cat = resp_cat.json()
        assert datos_cat["total"] == 7
        mapa_cat = {item["pn"]: item["tipo_producto"] for item in datos_cat["items"]}
        assert mapa_cat == {
            "56F4U00": "Tóner",
            "58D4U00": "Tóner",
            "66S4X00": "Tóner",
            "50F4X00": "Tóner",
            "50F0Z00": "Unidad de imagen",
            "56F0Z00": "Unidad de imagen",
            "66S0Z00": "Unidad de imagen",
        }
        assert "56F4H00" not in mapa_cat

        esperado = nombre_archivo_hoy(date.today())
        resp_hoy_1 = client.post("/api/v1/archivos/crear-hoy")
        assert resp_hoy_1.status_code == 200
        body_1 = resp_hoy_1.json()
        assert body_1["archivo"] == esperado
        assert body_1["creado"] is True
        assert esperado in body_1["archivos"]
        assert (tmp_path / esperado).is_file()

        resp_hoy_2 = client.post("/api/v1/archivos/crear-hoy")
        assert resp_hoy_2.status_code == 200
        assert resp_hoy_2.json()["creado"] is False

    def test_registrar_lote_exitoso_y_rechazo_formula_inyectada(self, tmp_path: Path) -> None:
        client, archivo_xlsx = _crear_cliente_aislado(tmp_path)

        payload_lote = {
            "archivo": archivo_xlsx.name,
            "permitir_duplicados": False,
            "registros": [
                {
                    "serial": "CAB250972E8E",
                    "tipo_producto": "Tóner",
                    "pn": "78C4UK0",
                    "cantidad": 1,
                },
                {
                    "serial": "CAB250972E9F",
                    "tipo_producto": "Tóner",
                    "pn": "50F4U00",
                    "cantidad": 1,
                },
                {
                    "serial": "CAB250972E8E",
                    "tipo_producto": "Tóner",
                    "pn": "78C4UK0",
                    "cantidad": 1,
                },
                {
                    "serial": "=" + "SUM(A1:A10)",
                    "tipo_producto": "Tóner",
                    "pn": "78C4UK0",
                    "cantidad": 1,
                },
            ],
        }

        resp = client.post("/api/v1/registrar-lote", json=payload_lote)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_recibidos"] == 4
        assert data["total_registrados"] == 2
        assert data["total_duplicados"] == 1
        assert data["total_errores"] == 1
        assert data["suma_total"] == 2
        assert Path(data["ruta_respaldo"]).is_file()
        assert len(data["sha256_respaldo"]) == 64

        estados = [it["estado"] for it in data["items"]]
        assert estados == ["registrado", "registrado", "duplicado", "error"]
        assert "inyección de fórmula" in data["items"][3]["mensaje"].lower()

    def test_limpiar_registros_sp_200_y_path_traversal_400(self, tmp_path: Path) -> None:
        client, archivo_xlsx = _crear_cliente_aislado(tmp_path)

        # Registrar primero 2 suministros para poblar la hoja.
        resp_lote = client.post(
            "/api/v1/registrar-lote",
            json={
                "archivo": archivo_xlsx.name,
                "registros": [
                    {"serial": "CAB-LIMP-001", "tipo_producto": "Tóner", "pn": "78C4UK0"},
                    {"serial": "CAB-LIMP-002", "tipo_producto": "Tóner", "pn": "50F4U00"},
                ],
            },
        )
        assert resp_lote.status_code == 200
        assert resp_lote.json()["total_registrados"] == 2

        # Limpiar hoja SP -> 200 OK, 0 ocupadas, 8 libres, respaldo en _respaldos/.
        resp_limpiar = client.post(
            "/api/v1/registros/limpiar",
            json={"archivo": archivo_xlsx.name},
        )
        assert resp_limpiar.status_code == 200
        body = resp_limpiar.json()
        assert body["estado"]["filas_ocupadas"] == 0
        assert body["estado"]["filas_libres"] == 8
        assert body["estado"]["fila_total"] == 17
        assert body["estado"]["suma_total"] == 0
        ruta_respaldo = Path(body["ruta_respaldo"])
        assert ruta_respaldo.is_file()
        assert ruta_respaldo.parent == tmp_path / "_respaldos"

        # Path Traversal debe rechazarse con 400 RUTA_INVALIDA.
        ruta_maliciosa = ".." + "/evil.xlsx"
        resp_traversal = client.post(
            "/api/v1/registros/limpiar",
            json={"archivo": ruta_maliciosa},
        )
        assert resp_traversal.status_code == 400
        assert resp_traversal.json()["codigo"] == "RUTA_INVALIDA"
