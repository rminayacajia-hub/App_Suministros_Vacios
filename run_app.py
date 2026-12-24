"""Punto de entrada local (desarrollo y ejecutable PyInstaller) para Uvicorn."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Mapping
from pathlib import Path

import uvicorn

# Asegura que el paquete bajo src/ sea importable en desarrollo al ejecutar `python run_app.py`.
_ES_CONGELADO = bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))
if not _ES_CONGELADO:
    RAIZ_PROYECTO = Path(__file__).resolve().parent
    RUTA_SRC = RAIZ_PROYECTO / "src"
    if RUTA_SRC.is_dir() and str(RUTA_SRC) not in sys.path:
        sys.path.insert(0, str(RUTA_SRC))

from suministros_app.config import Settings, obtener_settings  # noqa: E402
from suministros_app.infrastructure.runtime.logging_archivo import (  # noqa: E402
    configurar_logging_archivo,
)
from suministros_app.presentation.main import app  # noqa: E402
from suministros_app.runtime_paths import obtener_directorio_base_operativo  # noqa: E402

logger = logging.getLogger("suministros_app.launcher")


def construir_url_local(host: str, port: int) -> str:
    """Construye la URL HTTP local normalizando `0.0.0.0` a `127.0.0.1`."""
    host_limpio = (host or "127.0.0.1").strip()
    if host_limpio in {"0.0.0.0", "::", ""}:
        host_limpio = "127.0.0.1"
    return f"http://{host_limpio}:{port}"


def verificar_instancia_activa(url_health: str, timeout_segundos: float = 1.0) -> bool:
    """Comprueba si ya existe una instancia local activa respondiendo HTTP 200.

    Usa un `ProxyHandler({})` vacío para evitar que un proxy corporativo intercepte
    las peticiones a `127.0.0.1`.
    """
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    solicitud = urllib.request.Request(url_health, method="GET")
    try:
        with opener.open(solicitud, timeout=timeout_segundos) as respuesta:
            return getattr(respuesta, "status", 0) == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def debe_activar_auto_apagado(
    settings: Settings,
    *,
    cli_sin_auto_apagado: bool = False,
    environ: Mapping[str, str] | None = None,
) -> bool:
    """Determina si el auto-apagado por cierre de pestañas debe activarse."""
    env = environ if environ is not None else os.environ
    if cli_sin_auto_apagado:
        return False
    if env.get("PYTEST_CURRENT_TEST") or env.get("CI", "").lower() == "true":
        return False
    return settings.auto_apagado_efectivo


def programar_apertura_navegador(
    url: str,
    retraso_segundos: float = 1.2,
) -> threading.Timer:
    """Programa de forma no bloqueante la apertura de la URL local en el navegador."""
    timer = threading.Timer(retraso_segundos, webbrowser.open, args=(url,))
    timer.daemon = True
    timer.start()
    return timer


def parsear_argumentos(argv: list[str] | None = None) -> argparse.Namespace:
    """Analiza los argumentos CLI opcionales de arranque."""
    parser = argparse.ArgumentParser(
        description="Inicia el servidor local de Registro de Suministros Vacíos.",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="No abrir automáticamente el navegador web al iniciar el servidor.",
    )
    parser.add_argument(
        "--sin-auto-apagado",
        action="store_true",
        help="Desactiva el auto-apagado automático al cerrar todas las pestañas.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Inicia el servidor Uvicorn en modo oculto/local con instancia única y apagado limpio."""
    configurar_logging_archivo(obtener_directorio_base_operativo())

    args = parsear_argumentos(argv)
    settings = obtener_settings()
    url_local = construir_url_local(settings.app_host, settings.app_port)
    url_health = f"{url_local}/api/v1/health"

    if verificar_instancia_activa(url_health):
        logger.info("Instancia local ya activa en %s; reutilizando sesión.", url_local)
        if settings.app_abrir_navegador and not args.no_browser:
            webbrowser.open(url_local)
        return

    timer_navegador: threading.Timer | None = None
    if settings.app_abrir_navegador and not args.no_browser:
        timer_navegador = programar_apertura_navegador(url_local)

    config_uv = uvicorn.Config(
        app,
        host=settings.app_host,
        port=settings.app_port,
        log_config=None,
    )
    server = uvicorn.Server(config_uv)

    gestor = app.state.gestor_ciclo_vida
    auto_apagado_activo = debe_activar_auto_apagado(
        settings,
        cli_sin_auto_apagado=args.sin_auto_apagado,
    )
    gestor.configurar_habilitado(auto_apagado_activo)
    gestor.establecer_callback_apagado(lambda: setattr(server, "should_exit", True))
    gestor.iniciar()

    try:
        logger.info(
            "Iniciando servidor local en %s (auto_apagado=%s).",
            url_local,
            auto_apagado_activo,
        )
        server.run()
    finally:
        if timer_navegador is not None:
            timer_navegador.cancel()
        gestor.detener()


if __name__ == "__main__":
    main()
