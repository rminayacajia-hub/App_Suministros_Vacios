"""Composición de la aplicación FastAPI, inyección de dependencias y manejo de errores."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from functools import partial
from pathlib import Path

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from suministros_app import __version__
from suministros_app.application.escanear_suministro import EscanearSuministroUseCase
from suministros_app.application.limpiar_registros import LimpiarRegistrosUseCase
from suministros_app.application.listar_registros import ListarRegistrosUseCase
from suministros_app.application.registrar_lote import RegistrarLoteUseCase
from suministros_app.application.registrar_suministro import RegistrarSuministroUseCase
from suministros_app.config import Settings, obtener_settings
from suministros_app.domain.exceptions import (
    ArchivoBloqueadoError,
    ArchivoNoEncontradoError,
    DominioError,
    EstructuraExcelInvalidaError,
    FormulaInyectadaError,
    ImagenInvalidaError,
    RutaInvalidaError,
    SerialDuplicadoError,
)
from suministros_app.infrastructure.excel.factory import crear_repositorio_excel
from suministros_app.infrastructure.excel.gestor_respaldos import GestorRespaldosExcel
from suministros_app.infrastructure.runtime.gestor_ciclo_vida import GestorCicloVidaServidor
from suministros_app.infrastructure.security.validador_imagen import ValidadorArchivoImagen
from suministros_app.infrastructure.security.validador_rutas import validar_ruta_excel
from suministros_app.infrastructure.vision.extractor_compuesto import ExtractorCompuestoSuministro
from suministros_app.infrastructure.vision.extractor_local import ExtractorLocalBarcodeOcr
from suministros_app.presentation.routes import router
from suministros_app.runtime_paths import resolver_recurso_interno

DIRECTORIO_STATIC: Path = resolver_recurso_interno("presentation", "static")
CSP_ESTRICTO = (
    "default-src 'self'; "
    "img-src 'self' blob: data:; "
    "style-src 'self'; "
    "script-src 'self'; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)
logger = logging.getLogger(__name__)


def _registrar_manejadores_excepciones(app: FastAPI) -> None:
    """Traduce las excepciones de dominio en respuestas HTTP JSON claras en español."""

    @app.exception_handler(SerialDuplicadoError)
    async def manejar_serial_duplicado(
        _request: Request, exc: SerialDuplicadoError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "codigo": "SERIAL_DUPLICADO",
                "detalle": str(exc),
                "serial": exc.serial,
                "fila_existente": exc.fila_existente,
            },
        )

    @app.exception_handler(ArchivoBloqueadoError)
    async def manejar_archivo_bloqueado(
        _request: Request, exc: ArchivoBloqueadoError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_423_LOCKED,
            content={"codigo": "ARCHIVO_BLOQUEADO", "detalle": str(exc)},
        )

    @app.exception_handler(ArchivoNoEncontradoError)
    async def manejar_archivo_no_encontrado(
        _request: Request, exc: ArchivoNoEncontradoError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"codigo": "ARCHIVO_NO_ENCONTRADO", "detalle": str(exc)},
        )

    @app.exception_handler(RutaInvalidaError)
    async def manejar_ruta_invalida(_request: Request, exc: RutaInvalidaError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"codigo": "RUTA_INVALIDA", "detalle": str(exc)},
        )

    @app.exception_handler(ImagenInvalidaError)
    async def manejar_imagen_invalida(_request: Request, exc: ImagenInvalidaError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"codigo": "IMAGEN_INVALIDA", "detalle": str(exc)},
        )

    @app.exception_handler(FormulaInyectadaError)
    async def manejar_formula_inyectada(
        _request: Request, exc: FormulaInyectadaError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"codigo": "FORMULA_INYECTADA", "detalle": str(exc)},
        )

    @app.exception_handler(EstructuraExcelInvalidaError)
    async def manejar_estructura_invalida(
        _request: Request, exc: EstructuraExcelInvalidaError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"codigo": "ESTRUCTURA_EXCEL_INVALIDA", "detalle": str(exc)},
        )

    @app.exception_handler(DominioError)
    async def manejar_dominio_error(_request: Request, exc: DominioError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"codigo": "ERROR_DOMINIO", "detalle": str(exc)},
        )

    @app.exception_handler(Exception)
    async def manejar_error_interno(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Error interno no controlado en la aplicación: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "codigo": "ERROR_INTERNO",
                "detalle": "Ocurrió un error interno inesperado al procesar la solicitud.",
            },
        )


def crear_app(
    settings: Settings | None = None,
    gestor_ciclo_vida: GestorCicloVidaServidor | None = None,
) -> FastAPI:
    """Construye y configura la instancia principal de FastAPI con todas sus dependencias."""
    cfg = settings or obtener_settings()

    aplicacion = FastAPI(
        title="App Suministros Vacíos",
        description="Identificación local de seriales de suministros vacíos y registro en Excel.",
        version=__version__,
    )

    @aplicacion.middleware("http")
    async def agregar_cabeceras_seguridad(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        """Aplica cabeceras HTTP defensivas OWASP en todas las respuestas."""
        respuesta = await call_next(request)
        respuesta.headers.setdefault("X-Content-Type-Options", "nosniff")
        respuesta.headers.setdefault("X-Frame-Options", "DENY")
        respuesta.headers.setdefault("Referrer-Policy", "no-referrer")
        respuesta.headers.setdefault("Content-Security-Policy", CSP_ESTRICTO)
        return respuesta

    # Ensamblaje de adaptadores y casos de uso (Composition Root).
    directorio_excel = cfg.ruta_excel_dir
    validador_ruta = partial(validar_ruta_excel, directorio_base=directorio_excel)
    repositorio_factory = partial(
        crear_repositorio_excel,
        refrescar_pivot=cfg.excel_refresh_pivot,
    )
    validador_imagen = ValidadorArchivoImagen(max_upload_bytes=cfg.max_upload_bytes)
    extractor_local = ExtractorLocalBarcodeOcr(tesseract_cmd=cfg.tesseract_cmd)
    extractor = ExtractorCompuestoSuministro(extractor_local=extractor_local)
    gestor_respaldos = GestorRespaldosExcel(max_backup_count=cfg.max_backup_count)
    gestor_ciclo = gestor_ciclo_vida or GestorCicloVidaServidor(
        habilitado=cfg.auto_apagado_efectivo,
        gracia_cierre_segundos=cfg.app_gracia_cierre_segundos,
        timeout_inactividad_segundos=cfg.app_timeout_inactividad_segundos,
    )

    aplicacion.state.settings = cfg
    aplicacion.state.gestor_ciclo_vida = gestor_ciclo
    aplicacion.state.uc_escanear = EscanearSuministroUseCase(
        validador_imagen=validador_imagen,
        extractor=extractor,
    )
    aplicacion.state.uc_registrar = RegistrarSuministroUseCase(
        validador_ruta=validador_ruta,
        gestor_respaldos=gestor_respaldos,
        repositorio_factory=repositorio_factory,
    )
    aplicacion.state.uc_registrar_lote = RegistrarLoteUseCase(
        validador_ruta=validador_ruta,
        gestor_respaldos=gestor_respaldos,
        repositorio_factory=repositorio_factory,
    )
    aplicacion.state.uc_listar = ListarRegistrosUseCase(
        directorio_excel=directorio_excel,
        validador_ruta=validador_ruta,
        repositorio_factory=repositorio_factory,
    )
    aplicacion.state.uc_limpiar = LimpiarRegistrosUseCase(
        validador_ruta=validador_ruta,
        gestor_respaldos=gestor_respaldos,
        repositorio_factory=repositorio_factory,
    )

    directorio_static = resolver_recurso_interno("presentation", "static")
    if directorio_static.is_dir():
        aplicacion.mount("/static", StaticFiles(directory=str(directorio_static)), name="static")

    _registrar_manejadores_excepciones(aplicacion)
    aplicacion.include_router(router)
    return aplicacion


app = crear_app()
