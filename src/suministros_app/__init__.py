"""Paquete principal de la aplicación de registro de suministros vacíos."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

VERSION_RESPALDO = "0.3.1"


def obtener_version_paquete() -> str:
    """Obtiene la versión instalada del paquete `suministros-app` con fallback seguro."""
    try:
        return version("suministros-app")
    except PackageNotFoundError:
        return VERSION_RESPALDO


__version__ = obtener_version_paquete()
__all__ = ["VERSION_RESPALDO", "__version__", "obtener_version_paquete"]
