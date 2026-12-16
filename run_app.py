"""Punto de entrada local (desarrollo y ejecutable PyInstaller) para Uvicorn."""

from __future__ import annotations

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn

# Asegura que el paquete bajo src/ sea importable en desarrollo al ejecutar `python run_app.py`.
_ES_CONGELADO = bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))
if not _ES_CONGELADO:
    RAIZ_PROYECTO = Path(__file__).resolve().parent
    RUTA_SRC = RAIZ_PROYECTO / "src"
    if RUTA_SRC.is_dir() and str(RUTA_SRC) not in sys.path:
        sys.path.insert(0, str(RUTA_SRC))

from suministros_app.config import obtener_settings  # noqa: E402
from suministros_app.presentation.main import app  # noqa: E402


def construir_url_local(host: str, port: int) -> str:
    """Construye la URL HTTP local normalizando `0.0.0.0` a `127.0.0.1`."""
    host_limpio = (host or "127.0.0.1").strip()
    if host_limpio in {"0.0.0.0", "::", ""}:
        host_limpio = "127.0.0.1"
    return f"http://{host_limpio}:{port}"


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
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Inicia el servidor Uvicorn con el objeto `app` (compatible con PyInstaller)."""
    args = parsear_argumentos(argv)
    settings = obtener_settings()
    timer_navegador: threading.Timer | None = None

    if settings.app_abrir_navegador and not args.no_browser:
        url_local = construir_url_local(settings.app_host, settings.app_port)
        timer_navegador = programar_apertura_navegador(url_local)

    try:
        uvicorn.run(
            app,
            host=settings.app_host,
            port=settings.app_port,
            reload=False,
        )
    finally:
        if timer_navegador is not None:
            timer_navegador.cancel()


if __name__ == "__main__":
    main()
