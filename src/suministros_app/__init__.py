"""Paquete principal de la aplicación de registro de suministros vacíos."""

from __future__ import annotations

import tomllib
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from suministros_app.runtime_paths import es_ejecutable_congelado

NOMBRE_PAQUETE = "suministros-app"
VERSION_RESPALDO = "0.4.0"


def _leer_version_pyproject() -> str | None:
    """Lee la versión declarada en `pyproject.toml` cuando el archivo existe y es válido."""
    try:
        ruta_pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
        if not ruta_pyproject.is_file():
            return None
        with ruta_pyproject.open("rb") as archivo:
            datos = tomllib.load(archivo)
    except (OSError, tomllib.TOMLDecodeError, IndexError):
        return None

    proyecto = datos.get("project")
    if isinstance(proyecto, dict):
        version_declarada = proyecto.get("version")
        if isinstance(version_declarada, str) and version_declarada.strip():
            return version_declarada.strip()
    return None


def obtener_version_paquete() -> str:
    """Obtiene la versión vigente del paquete `suministros-app`.

    - En desarrollo (no congelado): prioriza `pyproject.toml` para evitar desfases
      con los metadatos cacheados en `.venv`.
    - En ejecutable congelado (`.exe`) o si `pyproject.toml` no existe:
      consulta `importlib.metadata.version` con respaldo seguro en `VERSION_RESPALDO`.
    """
    if not es_ejecutable_congelado():
        version_pyproject = _leer_version_pyproject()
        if version_pyproject is not None:
            return version_pyproject

    try:
        return version(NOMBRE_PAQUETE)
    except PackageNotFoundError:
        return VERSION_RESPALDO


__version__ = obtener_version_paquete()
__all__ = ["NOMBRE_PAQUETE", "VERSION_RESPALDO", "__version__", "obtener_version_paquete"]
