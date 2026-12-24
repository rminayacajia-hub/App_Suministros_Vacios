"""Configuración tipada de la aplicación mediante pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from suministros_app.runtime_paths import (
    es_ejecutable_congelado,
    obtener_directorio_base_operativo,
)


class Settings(BaseSettings):
    """Parámetros de configuración cargados desde variables de entorno o archivo `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_host: str = Field(default="127.0.0.1", description="Host de escucha local.")
    app_port: int = Field(default=8000, ge=1, le=65535, description="Puerto HTTP local.")
    app_abrir_navegador: bool = Field(
        default=True,
        description="Indica si `run_app.py` abre automáticamente el navegador al iniciar.",
    )
    app_auto_apagado: bool | None = Field(
        default=None,
        description=(
            "Activa el auto-apagado limpio al cerrar el navegador. "
            "Si es None, se activa automáticamente solo en el ejecutable congelado (.exe)."
        ),
    )
    app_gracia_cierre_segundos: float = Field(
        default=8.0,
        ge=2.0,
        le=60.0,
        description="Segundos de gracia tras cerrar la última pestaña para tolerar recargas F5.",
    )
    app_timeout_inactividad_segundos: float = Field(
        default=20.0,
        ge=10.0,
        le=300.0,
        description="Segundos máximos sin heartbeat antes de considerar cerrada una pestaña.",
    )
    excel_dir: str = Field(
        default="Suministros_Vacios",
        description="Directorio operativo de archivos Excel.",
    )
    tesseract_cmd: str = Field(
        default=r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        description="Ruta al ejecutable de Tesseract OCR.",
    )
    excel_refresh_pivot: bool = Field(
        default=True,
        description="Indica si se debe refrescar la Tabla Dinámica de Hoja1 al guardar .xls.",
    )
    max_backup_count: int = Field(
        default=30,
        ge=1,
        le=500,
        description="Cantidad máxima de respaldos retenidos por archivo.",
    )
    max_upload_mb: int = Field(
        default=15,
        ge=1,
        le=50,
        description="Tamaño máximo de imagen cargada en megabytes.",
    )
    gemini_api_key: str | None = Field(
        default=None,
        description="Clave opcional para Fase 2 (IA Visión).",
    )
    plantilla_sp: str = Field(
        default="Sitio / Cliente",
        description="Nombre del sitio/cliente para la columna SP al crear la plantilla diaria.",
    )
    plantilla_contacto: str = Field(
        default="Contacto Responsable",
        description="Nombre de contacto para la columna CONTACTO al crear la plantilla diaria.",
    )
    plantilla_telefono: str = Field(
        default="0000000000",
        description="Teléfono de contacto para la columna TELEFONO al crear la plantilla diaria.",
    )
    plantilla_direccion: str = Field(
        default="Dirección de recolección",
        description="Dirección para la columna DIRECCION al crear la plantilla diaria.",
    )
    plantilla_ciudad: str = Field(
        default="CIUDAD",
        description="Ciudad para la columna CIUDAD al crear la plantilla diaria.",
    )

    def __init__(self, **values: Any) -> None:
        """Resuelve el archivo `.env` desde la carpeta operativa si no se pasó `_env_file`."""
        if "_env_file" not in values:
            env_operativo = obtener_directorio_base_operativo() / ".env"
            values["_env_file"] = env_operativo if env_operativo.is_file() else ".env"
        super().__init__(**values)

    @property
    def datos_base_plantilla(self) -> tuple[str, str, str, str, str]:
        """Devuelve la tupla de valores base `C:G` para generar la plantilla diaria."""
        return (
            self.plantilla_sp,
            self.plantilla_contacto,
            self.plantilla_telefono,
            self.plantilla_direccion,
            self.plantilla_ciudad,
        )

    @property
    def ruta_excel_dir(self) -> Path:
        """Devuelve la ruta absoluta resuelta de la carpeta operativa de Excel."""
        ruta = Path(self.excel_dir)
        if ruta.is_absolute():
            return ruta.resolve()
        return (obtener_directorio_base_operativo() / ruta).resolve()

    @property
    def auto_apagado_efectivo(self) -> bool:
        """Retorna si el auto-apagado debe activarse según configuración o modo congelado."""
        if self.app_auto_apagado is None:
            return es_ejecutable_congelado()
        return self.app_auto_apagado

    @property
    def max_upload_bytes(self) -> int:
        """Tamaño máximo permitido para imágenes expresado en bytes."""
        return self.max_upload_mb * 1024 * 1024


@lru_cache(maxsize=1)
def obtener_settings() -> Settings:
    """Retorna una instancia cacheada de la configuración de la aplicación."""
    return Settings()
