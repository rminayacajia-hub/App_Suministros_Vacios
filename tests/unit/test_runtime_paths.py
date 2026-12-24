"""Pruebas unitarias para resolución dual de rutas (`runtime_paths.py`), versión y `run_app.py`."""

from __future__ import annotations

import sys
import threading
import tomllib
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import run_app

import suministros_app
from suministros_app import VERSION_RESPALDO, obtener_version_paquete
from suministros_app.runtime_paths import (
    es_ejecutable_congelado,
    obtener_directorio_base_operativo,
    obtener_directorio_recursos,
    resolver_recurso_interno,
)


class TestRuntimePathsDesarrollo:
    """Valida resolución de rutas en modo desarrollo (`sys.frozen` falso)."""

    def test_es_ejecutable_congelado_es_falso(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delattr(sys, "frozen", raising=False)
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)

        assert es_ejecutable_congelado() is False

    def test_directorios_y_recurso_interno_en_desarrollo(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.delattr(sys, "frozen", raising=False)
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)

        dir_recursos = obtener_directorio_recursos()
        dir_operativo = obtener_directorio_base_operativo()
        favicon = resolver_recurso_interno("presentation", "static", "favicon.svg")

        assert dir_recursos.name == "src"
        assert (dir_recursos / "suministros_app").is_dir()
        assert dir_operativo == Path.cwd().resolve()
        assert favicon.is_file()
        assert favicon.name == "favicon.svg"


class TestRuntimePathsCongelado:
    """Valida resolución de rutas en modo congelado PyInstaller (`--onedir`)."""

    def test_rutas_en_modo_pyinstaller(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        dir_meipass = tmp_path / "_internal"
        archivo_favicon = (
            dir_meipass / "suministros_app" / "presentation" / "static" / "favicon.svg"
        )
        archivo_favicon.parent.mkdir(parents=True, exist_ok=True)
        archivo_favicon.write_text("<svg></svg>", encoding="utf-8")

        ruta_exe = tmp_path / "App.exe"
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "_MEIPASS", str(dir_meipass), raising=False)
        monkeypatch.setattr(sys, "executable", str(ruta_exe), raising=False)

        assert es_ejecutable_congelado() is True
        assert obtener_directorio_recursos() == dir_meipass.resolve()
        assert obtener_directorio_base_operativo() == tmp_path.resolve()
        assert resolver_recurso_interno("presentation", "static", "favicon.svg") == (
            archivo_favicon.resolve()
        )


class TestRuntimePathsSeguridad:
    """Valida bloqueo estricto contra Path Traversal y rutas absolutas."""

    def test_rechaza_path_traversal_con_dos_puntos(self) -> None:
        with pytest.raises(ValueError, match="salir del directorio de recursos"):
            resolver_recurso_interno("..", "..", "etc")

    def test_rechaza_ruta_absoluta(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="rutas absolutas"):
            resolver_recurso_interno(str(tmp_path.resolve()))


class TestVersionDinamica:
    """Valida resolución dinámica de versión en desarrollo, congelado y fallback seguro."""

    def test_obtener_version_paquete_devuelve_version_instalada(self) -> None:
        pyproject_path = Path(__file__).resolve().parents[2] / "pyproject.toml"
        version_pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))["project"][
            "version"
        ]
        version_actual = obtener_version_paquete()

        assert version_actual == version_pyproject
        assert suministros_app.__version__ == version_actual

    def test_desarrollo_prioriza_pyproject_sobre_metadata_desactualizada(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(suministros_app, "es_ejecutable_congelado", lambda: False)
        monkeypatch.setattr(suministros_app, "_leer_version_pyproject", lambda: "9.9.9")
        monkeypatch.setattr(suministros_app, "version", lambda _nombre: "0.1.0")

        assert obtener_version_paquete() == "9.9.9"

    def test_modo_congelado_ignora_pyproject_y_lee_importlib_metadata(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        mock_pyproject = MagicMock(return_value="9.9.9")
        monkeypatch.setattr(suministros_app, "es_ejecutable_congelado", lambda: True)
        monkeypatch.setattr(suministros_app, "_leer_version_pyproject", mock_pyproject)
        monkeypatch.setattr(suministros_app, "version", lambda _nombre: "1.2.3")

        assert obtener_version_paquete() == "1.2.3"
        mock_pyproject.assert_not_called()

    @pytest.mark.parametrize("congelado", [False, True])
    def test_obtener_version_paquete_usa_respaldo_si_no_existe_metadato(
        self,
        monkeypatch: pytest.MonkeyPatch,
        congelado: bool,
    ) -> None:
        def _lanzar_no_encontrado(_nombre: str) -> str:
            raise PackageNotFoundError("suministros-app")

        monkeypatch.setattr(suministros_app, "es_ejecutable_congelado", lambda: congelado)
        monkeypatch.setattr(suministros_app, "_leer_version_pyproject", lambda: None)
        monkeypatch.setattr(suministros_app, "version", _lanzar_no_encontrado)

        assert obtener_version_paquete() == VERSION_RESPALDO


class TestRunApp:
    """Valida helpers de arranque local y apertura controlada del navegador en `run_app.py`."""

    @pytest.mark.parametrize(
        ("host", "port", "esperado"),
        [
            ("127.0.0.1", 8000, "http://127.0.0.1:8000"),
            ("0.0.0.0", 8000, "http://127.0.0.1:8000"),
            ("::", 8080, "http://127.0.0.1:8080"),
            ("", 9000, "http://127.0.0.1:9000"),
            ("localhost", 8000, "http://localhost:8000"),
        ],
    )
    def test_construir_url_local(self, host: str, port: int, esperado: str) -> None:
        assert run_app.construir_url_local(host, port) == esperado

    def test_programar_apertura_navegador_invoca_webbrowser_open(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        evento = threading.Event()
        mock_open = MagicMock(side_effect=lambda _url: evento.set())
        monkeypatch.setattr(run_app.webbrowser, "open", mock_open)

        timer = run_app.programar_apertura_navegador(
            "http://127.0.0.1:8000",
            retraso_segundos=0.01,
        )
        try:
            assert isinstance(timer, threading.Timer)
            assert timer.daemon is True
            assert evento.wait(timeout=2.0) is True
            mock_open.assert_called_once_with("http://127.0.0.1:8000")
        finally:
            timer.cancel()

    def test_main_con_no_browser_no_abre_navegador(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        mock_open = MagicMock()
        mock_server = MagicMock()
        mock_server_cls = MagicMock(return_value=mock_server)
        monkeypatch.setattr(
            run_app,
            "configurar_logging_archivo",
            MagicMock(return_value=tmp_path / "logs" / "app.log"),
        )
        monkeypatch.setattr(run_app, "verificar_instancia_activa", lambda _url: False)
        monkeypatch.setattr(run_app.webbrowser, "open", mock_open)
        monkeypatch.setattr(run_app.uvicorn, "Server", mock_server_cls)

        assert run_app.parsear_argumentos(["--no-browser"]).no_browser is True
        run_app.main(argv=["--no-browser"])

        mock_open.assert_not_called()
        mock_server_cls.assert_called_once()
        mock_server.run.assert_called_once()
