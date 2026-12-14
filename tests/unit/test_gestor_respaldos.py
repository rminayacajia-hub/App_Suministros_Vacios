"""Pruebas unitarias para la generación de respaldos SHA-256 y rotación."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from suministros_app.domain.exceptions import ArchivoNoEncontradoError
from suministros_app.infrastructure.excel.gestor_respaldos import GestorRespaldosExcel


class TestGestorRespaldosExcel:
    """Verifica creación de respaldos con huella SHA-256 y política de retención."""

    def test_crea_respaldo_y_calcula_sha256_exacto(self, tmp_path: Path) -> None:
        archivo = tmp_path / "Suministros_Test.xlsx"
        contenido = b"contenido-binario-simulado-excel-2026"
        archivo.write_bytes(contenido)

        gestor = GestorRespaldosExcel(max_backup_count=5)
        info = gestor.crear_respaldo(archivo)

        assert info.ruta.is_file()
        assert info.ruta.parent == tmp_path / "_respaldos"
        assert info.ruta.read_bytes() == contenido
        assert info.sha256 == hashlib.sha256(contenido).hexdigest()

    def test_rota_respaldos_respetando_max_backup_count(self, tmp_path: Path) -> None:
        archivo = tmp_path / "Suministros_Rotacion.xlsx"
        archivo.write_bytes(b"v1")

        gestor = GestorRespaldosExcel(max_backup_count=3)
        creados: list[Path] = []
        tiempo_base = 1_700_000_000.0

        for idx in range(5):
            archivo.write_bytes(f"version-{idx}".encode())
            # Ajustar mtime creciente antes de respaldar para orden determinista en copy2.
            ts = tiempo_base + idx * 10
            os.utime(archivo, (ts, ts))
            info = gestor.crear_respaldo(archivo)
            creados.append(info.ruta)

        # Ejecutar una rotación adicional implícita al crear el último ya dejó 3.
        # Verificamos cuántos existen y cuáles sobrevivieron tras crear 5 respaldos.
        carpeta = tmp_path / "_respaldos"
        restantes = sorted(carpeta.glob("Suministros_Rotacion_*.xlsx"))

        assert len(restantes) == 3
        assert creados[0] not in restantes
        assert creados[1] not in restantes
        assert set(restantes) == set(creados[2:])

    def test_error_si_archivo_no_existe(self, tmp_path: Path) -> None:
        gestor = GestorRespaldosExcel(max_backup_count=5)
        with pytest.raises(ArchivoNoEncontradoError):
            gestor.crear_respaldo(tmp_path / "inexistente.xlsx")
