"""Pruebas unitarias para validación segura de imágenes y rutas contra Path Traversal."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from suministros_app.domain.exceptions import ImagenInvalidaError, RutaInvalidaError
from suministros_app.infrastructure.security.validador_imagen import ValidadorArchivoImagen
from suministros_app.infrastructure.security.validador_rutas import validar_ruta_excel


def _crear_imagen_en_memoria(formato: str, tamano: tuple[int, int] = (64, 64)) -> bytes:
    """Genera una imagen real válida en memoria con Pillow."""
    img = Image.new("RGB", tamano, color=(200, 220, 240))
    buf = BytesIO()
    img.save(buf, format=formato)
    return buf.getvalue()


class TestValidadorArchivoImagen:
    """Valida extensión, tamaño, magic bytes e integridad de imágenes."""

    @pytest.mark.parametrize(
        ("nombre", "formato"),
        [
            ("etiqueta.jpg", "JPEG"),
            ("etiqueta.jpeg", "JPEG"),
            ("etiqueta.png", "PNG"),
            ("etiqueta.webp", "WEBP"),
        ],
    )
    def test_acepta_imagenes_validas_por_magic_bytes(self, nombre: str, formato: str) -> None:
        validador = ValidadorArchivoImagen(max_upload_bytes=5 * 1024 * 1024)
        contenido = _crear_imagen_en_memoria(formato)
        assert validador.validar(contenido, nombre) == formato

    def test_rechaza_archivo_falso_con_extension_jpg(self) -> None:
        validador = ValidadorArchivoImagen()
        contenido_falso = b"Esto no es una imagen JPEG real, es texto plano."
        with pytest.raises(ImagenInvalidaError):
            validador.validar(contenido_falso, "falso.jpg")

    def test_rechaza_magic_bytes_jpeg_corrupto(self) -> None:
        validador = ValidadorArchivoImagen()
        corrupto = b"\xff\xd8\xff\xe0" + b"\x00" * 64
        with pytest.raises(ImagenInvalidaError):
            validador.validar(corrupto, "corrupto.jpg")

    def test_rechaza_tamano_excedido(self) -> None:
        validador = ValidadorArchivoImagen(max_upload_bytes=100)
        contenido = _crear_imagen_en_memoria("PNG", tamano=(200, 200))
        assert len(contenido) > 100
        with pytest.raises(ImagenInvalidaError, match="tamaño máximo"):
            validador.validar(contenido, "grande.png")

    @pytest.mark.parametrize("nombre", ["script.exe", "imagen.svg", "anim.gif", "sin_extension"])
    def test_rechaza_extensiones_no_permitidas(self, nombre: str) -> None:
        validador = ValidadorArchivoImagen()
        contenido = _crear_imagen_en_memoria("PNG")
        with pytest.raises(ImagenInvalidaError):
            validador.validar(contenido, nombre)

    def test_rechaza_archivo_vacio(self) -> None:
        validador = ValidadorArchivoImagen()
        with pytest.raises(ImagenInvalidaError):
            validador.validar(b"", "vacio.png")

    def test_acepta_jpeg_mpo_y_normaliza_a_jpeg(self, monkeypatch: pytest.MonkeyPatch) -> None:
        validador = ValidadorArchivoImagen(max_upload_bytes=5 * 1024 * 1024)
        contenido_jpeg = _crear_imagen_en_memoria("JPEG")

        class _FakeMpoImage:
            format = "MPO"

            def __enter__(self) -> _FakeMpoImage:
                return self

            def __exit__(self, *_args: object) -> None:
                return None

            def verify(self) -> None:
                return None

        monkeypatch.setattr(Image, "open", lambda _buf: _FakeMpoImage())

        assert validador.validar(contenido_jpeg, "foto_celular.jpg") == "JPEG"


class TestValidadorRutasExcel:
    """Valida defensa contra Path Traversal y restricciones de extensión Excel."""

    @pytest.mark.parametrize("nombre", ["reporte.xls", "reporte_2026.xlsx"])
    def test_acepta_nombre_base_valido(self, tmp_path: Path, nombre: str) -> None:
        ruta = validar_ruta_excel(nombre, tmp_path)
        assert ruta == (tmp_path / nombre).resolve()
        assert ruta.parent == tmp_path.resolve()

    @pytest.mark.parametrize(
        "nombre_malicioso",
        [
            "../secreto.xlsx",
            "..\\secreto.xls",
            "subcarpeta/archivo.xlsx",
            "subcarpeta\\archivo.xls",
            "/etc/passwd.xlsx",
            "C:\\Windows\\win.xls",
            "archivo\x00.xlsx",
            "archivo..oculto.xlsx",
            "archivo.csv",
            "archivo.xlsm",
            "",
            "   ",
        ],
    )
    def test_bloquea_path_traversal_y_rutas_invalidas(
        self,
        tmp_path: Path,
        nombre_malicioso: str,
    ) -> None:
        with pytest.raises(RutaInvalidaError):
            validar_ruta_excel(nombre_malicioso, tmp_path)
