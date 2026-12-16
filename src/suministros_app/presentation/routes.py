"""Rutas web y endpoints REST (`/api/v1/...`) de la aplicación."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.templating import Jinja2Templates

from suministros_app import __version__
from suministros_app.application.escanear_suministro import EscanearSuministroUseCase
from suministros_app.application.limpiar_registros import LimpiarRegistrosUseCase
from suministros_app.application.listar_registros import ListarRegistrosUseCase
from suministros_app.application.registrar_lote import RegistrarLoteUseCase
from suministros_app.application.registrar_suministro import RegistrarSuministroUseCase
from suministros_app.config import Settings
from suministros_app.domain.catalogo_pn import listar_catalogo_pn
from suministros_app.domain.entities import ItemLoteRegistro, SolicitudRegistro, TipoSuministro
from suministros_app.domain.lector_hid import interpretar_lectura_hid
from suministros_app.infrastructure.excel.generador_plantilla import (
    asegurar_archivo_hoy,
    nombre_archivo_hoy,
)
from suministros_app.presentation.schemas import (
    ArchivoHoyResponse,
    CatalogoPnItemResponse,
    CatalogoPnResponse,
    EstadoHojaSPResponse,
    HealthResponse,
    ListaArchivosResponse,
    ResultadoExtraccionResponse,
    ResultadoLecturaHidResponse,
    ResultadoLimpiarRegistrosResponse,
    ResultadoRegistroLoteResponse,
    ResultadoRegistroResponse,
    SolicitudLecturaHidRequest,
    SolicitudLimpiarRegistrosRequest,
    SolicitudRegistroLoteRequest,
    SolicitudRegistroRequest,
)
from suministros_app.runtime_paths import resolver_recurso_interno

DIRECTORIO_TEMPLATES = resolver_recurso_interno("presentation", "templates")
templates = Jinja2Templates(directory=str(DIRECTORIO_TEMPLATES))

MESES_ES: tuple[str, ...] = (
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sep",
    "oct",
    "nov",
    "dic",
)

router = APIRouter()


def formatear_fecha_espanol(fecha: date | None = None) -> str:
    """Formatea una fecha legible en español (ej. `16 dic 2026`) sin depender de locale."""
    fecha_obj = fecha or date.today()
    return f"{fecha_obj.day} {MESES_ES[fecha_obj.month - 1]} {fecha_obj.year}"


def obtener_settings_request(request: Request) -> Settings:
    """Obtiene la configuración activa desde el estado de la aplicación."""
    return request.app.state.settings


def obtener_uc_escanear(request: Request) -> EscanearSuministroUseCase:
    """Inyecta el caso de uso de escaneo de suministros."""
    return request.app.state.uc_escanear


def obtener_uc_registrar(request: Request) -> RegistrarSuministroUseCase:
    """Inyecta el caso de uso de registro en Excel."""
    return request.app.state.uc_registrar


def obtener_uc_registrar_lote(request: Request) -> RegistrarLoteUseCase:
    """Inyecta el caso de uso de registro por lote en Excel."""
    return request.app.state.uc_registrar_lote


def obtener_uc_listar(request: Request) -> ListarRegistrosUseCase:
    """Inyecta el caso de uso de listado de archivos y lectura de la hoja SP."""
    return request.app.state.uc_listar


def obtener_uc_limpiar(request: Request) -> LimpiarRegistrosUseCase:
    """Inyecta el caso de uso de limpieza segura de la hoja SP."""
    return request.app.state.uc_limpiar


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def vista_principal(
    request: Request,
    settings: Settings = Depends(obtener_settings_request),
) -> HTMLResponse:
    """Renderiza la interfaz web principal en español."""
    fecha_display = formatear_fecha_espanol()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "version": __version__,
            "max_upload_mb": settings.max_upload_mb,
            "tipos_suministro": [t.value for t in TipoSuministro],
            "nombre_archivo_hoy": nombre_archivo_hoy(),
            "fecha_hoy": fecha_display,
            "fecha_actual_display": fecha_display,
        },
    )


@router.get("/favicon.ico", include_in_schema=False)
def obtener_favicon() -> Response:
    """Sirve el favicon SVG como respuesta `200 OK` para eliminar 404 en `/favicon.ico`."""
    ruta_favicon = resolver_recurso_interno("presentation", "static", "favicon.svg")
    if ruta_favicon.is_file():
        return FileResponse(
            path=str(ruta_favicon),
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=86400"},
        )
    return Response(status_code=204)


@router.get("/api/v1/health", response_model=HealthResponse, tags=["Sistema"])
def healthcheck(settings: Settings = Depends(obtener_settings_request)) -> HealthResponse:
    """Verifica que el servicio local se encuentre activo."""
    return HealthResponse(
        estado="ok",
        version=__version__,
        directorio_excel=str(settings.ruta_excel_dir),
        modo_extraccion="local",
    )


@router.get("/api/v1/archivos", response_model=ListaArchivosResponse, tags=["Excel"])
def listar_archivos(
    uc_listar: ListarRegistrosUseCase = Depends(obtener_uc_listar),
) -> ListaArchivosResponse:
    """Lista los archivos `.xlsx` operativos disponibles en `Suministros_Vacios/`."""
    archivos = uc_listar.listar_archivos()
    return ListaArchivosResponse(
        archivos=archivos,
        total=len(archivos),
        archivo_hoy=nombre_archivo_hoy(),
    )


@router.get("/api/v1/catalogo-pn", response_model=CatalogoPnResponse, tags=["Catálogo"])
def obtener_catalogo_pn() -> CatalogoPnResponse:
    """Devuelve el catálogo inmutable de Part Numbers frecuentes de HVQ y su tipo."""
    items = [CatalogoPnItemResponse(**item) for item in listar_catalogo_pn()]
    return CatalogoPnResponse(items=items, total=len(items))


@router.post("/api/v1/archivos/crear-hoy", response_model=ArchivoHoyResponse, tags=["Excel"])
def crear_o_usar_archivo_hoy(
    settings: Settings = Depends(obtener_settings_request),
    uc_listar: ListarRegistrosUseCase = Depends(obtener_uc_listar),
) -> ArchivoHoyResponse:
    """Crea (si no existe) el archivo diario `Suministros_Vacios_HVQ_DD-MM-YYYY.xlsx`."""
    ruta, creado = asegurar_archivo_hoy(
        settings.ruta_excel_dir,
        datos_base=settings.datos_base_plantilla,
    )
    archivos = uc_listar.listar_archivos()
    return ArchivoHoyResponse(archivo=ruta.name, creado=creado, archivos=archivos)


@router.get("/api/v1/registros", response_model=EstadoHojaSPResponse, tags=["Excel"])
def obtener_registros(
    archivo: str = Query(..., min_length=1, description="Nombre del archivo Excel."),
    uc_listar: ListarRegistrosUseCase = Depends(obtener_uc_listar),
) -> EstadoHojaSPResponse:
    """Devuelve las filas actuales, espacios libres y total de la hoja `SP`."""
    estado = uc_listar.obtener_estado_sp(archivo)
    return EstadoHojaSPResponse.desde_entidad(estado)


@router.post("/api/v1/escanear", response_model=ResultadoExtraccionResponse, tags=["Visión"])
async def escanear_suministro(
    archivo: UploadFile = File(..., description="Fotografía de la etiqueta del suministro."),
    uc_escanear: EscanearSuministroUseCase = Depends(obtener_uc_escanear),
) -> ResultadoExtraccionResponse:
    """Recibe una fotografía por multipart/form-data y extrae serial, PN y tipo."""
    contenido = await archivo.read()
    nombre = archivo.filename or ""
    resultado = uc_escanear.ejecutar(contenido_imagen=contenido, nombre_archivo=nombre)
    return ResultadoExtraccionResponse.desde_entidad(resultado)


@router.post("/api/v1/registrar", response_model=ResultadoRegistroResponse, tags=["Excel"])
def registrar_suministro(
    payload: SolicitudRegistroRequest,
    uc_registrar: RegistrarSuministroUseCase = Depends(obtener_uc_registrar),
) -> ResultadoRegistroResponse:
    """Registra el suministro validado en la hoja `SP` creando respaldo previo."""
    solicitud = SolicitudRegistro(
        archivo=payload.archivo,
        serial=payload.serial,
        tipo_producto=payload.tipo_producto,
        pn=payload.pn,
        cantidad=payload.cantidad,
        permitir_duplicado=payload.permitir_duplicado,
    )
    resultado = uc_registrar.ejecutar(solicitud)
    return ResultadoRegistroResponse.desde_entidad(resultado)


@router.post("/api/v1/registrar-lote", response_model=ResultadoRegistroLoteResponse, tags=["Excel"])
def registrar_lote_suministros(
    payload: SolicitudRegistroLoteRequest,
    uc_registrar_lote: RegistrarLoteUseCase = Depends(obtener_uc_registrar_lote),
) -> ResultadoRegistroLoteResponse:
    """Registra múltiples suministros en la hoja `SP` con un único respaldo previo."""
    items = [
        ItemLoteRegistro(
            serial=item.serial,
            tipo_producto=item.tipo_producto,
            pn=item.pn,
            cantidad=item.cantidad,
            permitir_duplicado=item.permitir_duplicado,
        )
        for item in payload.registros
    ]
    resultado = uc_registrar_lote.ejecutar(
        nombre_archivo=payload.archivo,
        items=items,
        permitir_duplicados=payload.permitir_duplicados,
    )
    return ResultadoRegistroLoteResponse.desde_entidad(resultado)


@router.post(
    "/api/v1/registros/limpiar",
    response_model=ResultadoLimpiarRegistrosResponse,
    tags=["Excel"],
)
def limpiar_registros_sp(
    payload: SolicitudLimpiarRegistrosRequest,
    uc_limpiar: LimpiarRegistrosUseCase = Depends(obtener_uc_limpiar),
) -> ResultadoLimpiarRegistrosResponse:
    """Limpia los registros `H9:K16` y filas extra de la hoja `SP` creando respaldo previo."""
    estado_limpio, ruta_respaldo = uc_limpiar.ejecutar(payload.archivo)
    return ResultadoLimpiarRegistrosResponse(
        estado=EstadoHojaSPResponse.desde_entidad(estado_limpio),
        ruta_respaldo=ruta_respaldo,
        mensaje=(
            f"Hoja SP de '{estado_limpio.archivo}' limpiada correctamente "
            f"(0 ocupadas, {estado_limpio.filas_libres} libres). "
            "Se creó respaldo automático previo."
        ),
    )


@router.post(
    "/api/v1/lector/interpretar",
    response_model=ResultadoLecturaHidResponse,
    tags=["Lector HID"],
)
def interpretar_lectura_pistola(
    payload: SolicitudLecturaHidRequest,
) -> ResultadoLecturaHidResponse:
    """Normaliza y valida una lectura cruda enviada por pistola USB/Bluetooth HID."""
    resultado = interpretar_lectura_hid(
        payload.lectura,
        modo_esperado=payload.modo_esperado,
    )
    return ResultadoLecturaHidResponse.desde_entidad(resultado)
