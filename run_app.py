"""Punto de entrada local para ejecutar la aplicación web con Uvicorn."""

from __future__ import annotations

import sys
from pathlib import Path

import uvicorn

# Asegura que el paquete bajo src/ sea importable al ejecutar directamente `python run_app.py`.
RAIZ_PROYECTO = Path(__file__).resolve().parent
RUTA_SRC = RAIZ_PROYECTO / "src"
if str(RUTA_SRC) not in sys.path:
    sys.path.insert(0, str(RUTA_SRC))

from suministros_app.config import obtener_settings  # noqa: E402


def main() -> None:
    """Inicia el servidor Uvicorn en la dirección local configurada."""
    settings = obtener_settings()
    uvicorn.run(
        "suministros_app.presentation.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
