"""Resolución dual de rutas para ejecución en desarrollo y empaquetado PyInstaller (`--onedir`).

Separa estrictamente:
1. Recursos internos empaquetados (solo lectura: `templates/`, `static/`, `assets/`).
2. Directorio base operativo externo y persistente (`.env`, `Suministros_Vacios/`).
"""

from __future__ import annotations

import sys
from pathlib import Path


def es_ejecutable_congelado() -> bool:
    """Retorna `True` cuando la aplicación corre empaquetada con PyInstaller."""
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))


def obtener_directorio_recursos() -> Path:
    """Devuelve la raíz donde residen los recursos empaquetados del paquete `suministros_app`.

    - En modo congelado (PyInstaller): `Path(sys._MEIPASS).resolve()`.
    - En modo desarrollo: carpeta `src/` que contiene `suministros_app/`.
    """
    if es_ejecutable_congelado():
        return Path(sys._MEIPASS).resolve()  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def obtener_directorio_base_operativo() -> Path:
    """Devuelve la carpeta externa persistente para `.env` y `Suministros_Vacios/`.

    - En modo congelado (PyInstaller): carpeta que contiene el `.exe`.
    - En modo desarrollo: directorio de trabajo actual (`Path.cwd()`).
    """
    if es_ejecutable_congelado():
        return Path(sys.executable).resolve().parent
    return Path.cwd().resolve()


def resolver_recurso_interno(*partes: str) -> Path:
    """Resuelve una ruta interna bajo `suministros_app/` previniendo *Path Traversal*.

    Lanza `ValueError` si alguna parte intenta escapar del directorio de recursos
    del paquete (ej. rutas absolutas o secuencias `..`).
    """
    base_recursos = obtener_directorio_recursos()
    base_paquete = (base_recursos / "suministros_app").resolve()

    if any(Path(parte).is_absolute() for parte in partes):
        raise ValueError("No se permiten rutas absolutas al resolver recursos internos.")

    objetivo = base_paquete.joinpath(*partes).resolve()
    if not objetivo.is_relative_to(base_paquete) or not objetivo.is_relative_to(base_recursos):
        raise ValueError(
            "Ruta de recurso interno inválida: intenta salir del directorio de recursos."
        )
    return objetivo
