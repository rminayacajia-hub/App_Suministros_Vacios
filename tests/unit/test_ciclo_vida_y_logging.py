"""Pruebas unitarias para ciclo de vida del servidor, logging sin consola y `run_app.py`."""

from __future__ import annotations

import logging
import sys
import urllib.error
from logging.handlers import RotatingFileHandler
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import run_app

from suministros_app.config import Settings
from suministros_app.infrastructure.runtime.gestor_ciclo_vida import GestorCicloVidaServidor
from suministros_app.infrastructure.runtime.logging_archivo import (
    LOGGERS_GESTIONADOS,
    configurar_logging_archivo,
)


class _RelojControlado:
    """Reloj monotónico determinista para probar temporizadores sin `time.sleep`."""

    def __init__(self, inicio: float = 100.0) -> None:
        self._ahora = float(inicio)

    def __call__(self) -> float:
        return self._ahora

    def avanzar(self, segundos: float) -> None:
        self._ahora += float(segundos)


class TestGestorCicloVidaServidor:
    """Valida máquina de estados determinista, multi-pestaña, guarda Excel y token efímero."""

    def test_recarga_f5_cancela_apagado_pendiente(self) -> None:
        reloj = _RelojControlado(100.0)
        on_apagar = MagicMock()
        gestor = GestorCicloVidaServidor(
            habilitado=True,
            gracia_cierre_segundos=8.0,
            timeout_inactividad_segundos=20.0,
            on_apagar=on_apagar,
            reloj=reloj,
        )

        gestor.registrar_heartbeat("tab-1")
        assert gestor.notificar_cierre("tab-1") == 0

        # Antes de vencer los 8s de gracia, la pestaña recargada (F5) registra heartbeat.
        reloj.avanzar(3.0)
        assert gestor.evaluar_estado() is False
        assert gestor.registrar_heartbeat("tab-2") == 1

        # Aunque pase el tiempo original de gracia, el cierre quedó cancelado.
        reloj.avanzar(10.0)
        assert gestor.evaluar_estado() is False
        on_apagar.assert_not_called()
        assert gestor.apagado_disparado is False

    def test_multi_pestana_no_apaga_mientras_exista_cliente_activo(self) -> None:
        reloj = _RelojControlado(200.0)
        on_apagar = MagicMock()
        gestor = GestorCicloVidaServidor(
            habilitado=True,
            gracia_cierre_segundos=8.0,
            timeout_inactividad_segundos=20.0,
            on_apagar=on_apagar,
            reloj=reloj,
        )

        gestor.registrar_heartbeat("c1")
        gestor.registrar_heartbeat("c2")
        assert gestor.clientes_activos == 2

        assert gestor.notificar_cierre("c1") == 1
        reloj.avanzar(12.0)
        assert gestor.evaluar_estado() is False
        on_apagar.assert_not_called()

        # Renovar c2 mantiene viva la aplicación indefinidamente.
        gestor.registrar_heartbeat("c2")
        reloj.avanzar(15.0)
        assert gestor.evaluar_estado() is False
        on_apagar.assert_not_called()

    def test_cierre_real_dispara_on_apagar_una_sola_vez(self) -> None:
        reloj = _RelojControlado(300.0)
        on_apagar = MagicMock()
        gestor = GestorCicloVidaServidor(
            habilitado=True,
            gracia_cierre_segundos=8.0,
            timeout_inactividad_segundos=20.0,
            on_apagar=on_apagar,
            reloj=reloj,
        )

        gestor.registrar_heartbeat("c1")
        gestor.notificar_cierre("c1")

        reloj.avanzar(7.9)
        assert gestor.evaluar_estado() is False
        on_apagar.assert_not_called()

        reloj.avanzar(0.2)
        assert gestor.evaluar_estado() is True
        on_apagar.assert_called_once()
        assert gestor.apagado_disparado is True

        # Evaluaciones posteriores o solicitudes adicionales son idempotentes.
        reloj.avanzar(10.0)
        assert gestor.evaluar_estado() is False
        assert gestor.solicitar_apagado_inmediato() is False
        on_apagar.assert_called_once()

    def test_operacion_critica_pospone_apagado_hasta_salir_del_contexto(self) -> None:
        reloj = _RelojControlado(400.0)
        on_apagar = MagicMock()
        gestor = GestorCicloVidaServidor(
            habilitado=True,
            gracia_cierre_segundos=8.0,
            timeout_inactividad_segundos=20.0,
            on_apagar=on_apagar,
            reloj=reloj,
        )

        gestor.registrar_heartbeat("c1")
        gestor.notificar_cierre("c1")

        with gestor.operacion_critica():
            assert gestor.escrituras_activas == 1
            reloj.avanzar(15.0)
            assert gestor.evaluar_estado() is False
            on_apagar.assert_not_called()

        # Al concluir la escritura Excel crítica, el apagado diferido se dispara inmediatamente.
        assert gestor.escrituras_activas == 0
        assert gestor.apagado_disparado is True
        on_apagar.assert_called_once()

    def test_validar_token_acepta_exacto_y_rechaza_invalido_o_vacio(self) -> None:
        gestor = GestorCicloVidaServidor(habilitado=False)

        assert len(gestor.token_sesion) >= 32
        assert gestor.validar_token(gestor.token_sesion) is True
        assert gestor.validar_token(gestor.token_sesion + "x") is False
        assert gestor.validar_token("token-incorrecto") is False
        assert gestor.validar_token("") is False
        assert gestor.validar_token(None) is False


class TestLoggingArchivoSinConsola:
    """Valida protección de `stdout`/`stderr` nulos (`--noconsole`) y creación de `logs/app.log`."""

    def test_configurar_logging_archivo_con_streams_none_crea_app_log(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(sys, "stdout", None)
        monkeypatch.setattr(sys, "stderr", None)

        ruta_esperada = (tmp_path / "logs" / "app.log").resolve()
        try:
            ruta_log = configurar_logging_archivo(tmp_path)

            assert ruta_log == ruta_esperada
            assert ruta_log.is_file()
            assert sys.stdout is not None
            assert sys.stderr is not None
            assert sys.stdout.isatty() is False
            assert sys.stderr.isatty() is False

            # Escribir en el logger gestionado debe persistir sin errores en app.log.
            logging.getLogger("suministros_app").info("Prueba de logging sin consola")
            for handler in logging.getLogger("suministros_app").handlers:
                handler.flush()
            contenido = ruta_log.read_text(encoding="utf-8")
            assert "Prueba de logging sin consola" in contenido
        finally:
            for nombre in LOGGERS_GESTIONADOS:
                logger_obj = logging.getLogger(nombre)
                for handler in list(logger_obj.handlers):
                    if isinstance(handler, RotatingFileHandler):
                        try:
                            if Path(handler.baseFilename).resolve() == ruta_esperada:
                                logger_obj.removeHandler(handler)
                                handler.close()
                        except OSError:
                            continue


class TestRunAppInstanciaUnica:
    """Valida detección de instancia local activa y reutilización de navegador en `run_app.py`."""

    def test_verificar_instancia_activa_retorna_true_con_http_200(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        respuesta_mock = MagicMock()
        respuesta_mock.status = 200
        respuesta_mock.__enter__.return_value = respuesta_mock
        respuesta_mock.__exit__.return_value = False

        opener_mock = MagicMock()
        opener_mock.open.return_value = respuesta_mock
        monkeypatch.setattr(run_app.urllib.request, "build_opener", lambda *_args: opener_mock)

        assert run_app.verificar_instancia_activa("http://127.0.0.1:8000/api/v1/health") is True
        opener_mock.open.assert_called_once()

    def test_verificar_instancia_activa_retorna_false_ante_error_de_red(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        opener_mock = MagicMock()
        opener_mock.open.side_effect = urllib.error.URLError("Conexión rechazada")
        monkeypatch.setattr(run_app.urllib.request, "build_opener", lambda *_args: opener_mock)

        assert run_app.verificar_instancia_activa("http://127.0.0.1:8000/api/v1/health") is False

    def test_main_con_instancia_activa_abre_navegador_y_no_inicia_uvicorn(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        mock_open = MagicMock()
        mock_server_cls = MagicMock()
        mock_logging = MagicMock(return_value=tmp_path / "logs" / "app.log")
        settings_prueba = Settings(
            excel_dir=str(tmp_path),
            app_host="127.0.0.1",
            app_port=8123,
            app_abrir_navegador=True,
        )

        monkeypatch.setattr(run_app, "configurar_logging_archivo", mock_logging)
        monkeypatch.setattr(run_app, "obtener_settings", lambda: settings_prueba)
        monkeypatch.setattr(run_app, "verificar_instancia_activa", lambda _url: True)
        monkeypatch.setattr(run_app.webbrowser, "open", mock_open)
        monkeypatch.setattr(run_app.uvicorn, "Server", mock_server_cls)

        run_app.main(argv=[])

        mock_open.assert_called_once_with("http://127.0.0.1:8123")
        mock_server_cls.assert_not_called()
