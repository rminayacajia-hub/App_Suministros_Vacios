"""Validación estricta de rutas para prevenir ataques de Path Traversal."""

from __future__ import annotations

from pathlib import Path

from suministros_app.domain.exceptions import RutaInvalidaError

EXTENSIONES_EXCEL_PERMITIDAS: frozenset[str] = frozenset({".xls", ".xlsx"})


def validar_ruta_excel(nombre_archivo: str, directorio_base: Path) -> Path:
    """Valida que `nombre_archivo` sea un nombre base seguro dentro de `directorio_base`."""
    if not nombre_archivo or not nombre_archivo.strip():
        raise RutaInvalidaError("Debes seleccionar un archivo Excel válido.")

    if "\x00" in nombre_archivo:
        raise RutaInvalidaError("El nombre de archivo contiene caracteres nulos no permitidos.")

    if ".." in nombre_archivo or "/" in nombre_archivo or "\\" in nombre_archivo:
        raise RutaInvalidaError(
            "Ruta inválida: solo se permite el nombre base dentro de la carpeta operativa."
        )

    if Path(nombre_archivo).name != nombre_archivo:
        raise RutaInvalidaError("El nombre de archivo no es un nombre base válido.")

    extension = Path(nombre_archivo).suffix.lower()
    if extension not in EXTENSIONES_EXCEL_PERMITIDAS:
        raise RutaInvalidaError(
            f"Extensión no permitida ('{extension}'). Solo se admiten archivos .xls y .xlsx."
        )

    base_resuelta = directorio_base.resolve()
    ruta_resuelta = (base_resuelta / nombre_archivo).resolve()

    if not ruta_resuelta.is_relative_to(base_resuelta) or ruta_resuelta.parent != base_resuelta:
        raise RutaInvalidaError(
            "Acceso denegado: el archivo debe residir directamente dentro de Suministros_Vacios/."
        )

    return ruta_resuelta
