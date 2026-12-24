"""Configuración de logging rotativo a archivo seguro para ejecución sin consola."""

from __future__ import annotations

import io
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_MAX_BYTES = 2 * 1024 * 1024  # 2 MB
LOG_BACKUP_COUNT = 3
LOGGERS_GESTIONADOS: tuple[str, ...] = (
    "suministros_app",
    "uvicorn",
    "uvicorn.error",
    "uvicorn.access",
)
FORMATO_LOG = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"


class _StreamNuloSeguro(io.StringIO):
    """Stream en memoria seguro para entornos `--noconsole` donde stdout/stderr es `None`."""

    encoding: str = "utf-8"

    def write(self, s: str) -> int:
        """Descarta la salida sin acumular memoria ni fallar."""
        return len(s)

    def flush(self) -> None:
        """Operación no-op compatible con la interfaz de archivos."""

    def isatty(self) -> bool:
        """Indica explícitamente que no corresponde a una terminal interactiva."""
        return False


def asegurar_streams_estandar() -> None:
    """Reemplaza `sys.stdout` y/o `sys.stderr` si son `None` (modo PyInstaller `--noconsole`)."""
    if sys.stdout is None:
        sys.stdout = _StreamNuloSeguro()
    if sys.stderr is None:
        sys.stderr = _StreamNuloSeguro()


def _tiene_handler_archivo(logger: logging.Logger, ruta_objetivo: Path) -> bool:
    """Verifica si el logger ya posee un `RotatingFileHandler` apuntando a `ruta_objetivo`."""
    objetivo_resuelto = ruta_objetivo.resolve()
    for handler in logger.handlers:
        if isinstance(handler, RotatingFileHandler):
            try:
                if Path(handler.baseFilename).resolve() == objetivo_resuelto:
                    return True
            except OSError:
                continue
    return False


def configurar_logging_archivo(
    directorio_base: Path,
    nivel: int = logging.INFO,
) -> Path:
    """Configura logging rotativo en `<directorio_base>/logs/app.log` sin requerir consola.

    - Protege `sys.stdout` y `sys.stderr` cuando son `None` para prevenir `AttributeError`
      sobre `.isatty()` en Uvicorn u otras librerías.
    - Registra únicamente eventos operativos; nunca registra variables de `.env` ni secretos.
    """
    asegurar_streams_estandar()

    directorio_logs = (directorio_base / "logs").resolve()
    directorio_logs.mkdir(parents=True, exist_ok=True)
    ruta_log = (directorio_logs / "app.log").resolve()

    formateador = logging.Formatter(FORMATO_LOG)
    handler_archivo = RotatingFileHandler(
        filename=str(ruta_log),
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    handler_archivo.setLevel(nivel)
    handler_archivo.setFormatter(formateador)

    for nombre_logger in LOGGERS_GESTIONADOS:
        logger_obj = logging.getLogger(nombre_logger)
        logger_obj.setLevel(nivel)
        logger_obj.propagate = False
        if not _tiene_handler_archivo(logger_obj, ruta_log):
            logger_obj.addHandler(handler_archivo)

    return ruta_log
