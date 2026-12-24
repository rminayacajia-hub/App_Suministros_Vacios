<#
.SYNOPSIS
    Compila el ejecutable portable de App_Suministros_Vacios con PyInstaller (--onedir).
.DESCRIPTION
    Sincroniza los metadatos del paquete en el entorno virtual (.venv), obtiene la versión
    vigente desde Python, genera el icono de la aplicación si no existe, empaqueta el
    ejecutable con PyInstaller, sincroniza dist\App_Suministros_Vacios\.env apuntando
    EXCEL_DIR hacia <RaizProyecto>\Suministros_Vacios (sin exponer su contenido) y
    crea/actualiza el acceso directo en el Escritorio.
.PARAMETER OmitirActualizacionVenv
    Omite la ejecución de `pip install -e . --no-deps` antes de compilar.
.PARAMETER SinAccesoDirecto
    Omite la creación/actualización del acceso directo en el Escritorio.
#>
[CmdletBinding()]
param(
    [switch]$OmitirActualizacionVenv,
    [switch]$SinAccesoDirecto
)

$ErrorActionPreference = 'Stop'

$RaizProyecto = Split-Path -Parent $PSScriptRoot
$Escritorio = [Environment]::GetFolderPath('Desktop')

$PythonExe = Join-Path $RaizProyecto ".venv\Scripts\python.exe"
$PyInstallerExe = Join-Path $RaizProyecto ".venv\Scripts\pyinstaller.exe"

$DirBuild = Join-Path $RaizProyecto "build"
$RutaIcono = Join-Path $DirBuild "app_icon.ico"
$DirDistApp = Join-Path $RaizProyecto "dist\App_Suministros_Vacios"
$RutaExe = Join-Path $DirDistApp "App_Suministros_Vacios.exe"
$RutaRunApp = Join-Path $RaizProyecto "run_app.py"

$RutaTemplates = Join-Path $RaizProyecto "src\suministros_app\presentation\templates"
$RutaStatic = Join-Path $RaizProyecto "src\suministros_app\presentation\static"
$RutaAssets = Join-Path $RaizProyecto "src\suministros_app\infrastructure\excel\assets"
$RutaExcelDir = Join-Path $RaizProyecto "Suministros_Vacios"

# 1. Verificar herramientas del entorno virtual
if (-not (Test-Path -LiteralPath $PythonExe)) {
    Write-Error "No se encontró el intérprete de Python en '$PythonExe'. Crea y activa el entorno virtual (.venv) primero."
    exit 1
}

if (-not (Test-Path -LiteralPath $PyInstallerExe)) {
    Write-Error "No se encontró PyInstaller en '$PyInstallerExe'. Instálalo en .venv antes de compilar."
    exit 1
}

Push-Location -LiteralPath $RaizProyecto
try {
    # 2. Sincronizar metadatos del paquete en .venv
    if (-not $OmitirActualizacionVenv) {
        Write-Host "[1/6] Sincronizando metadatos del paquete en .venv (pip install -e . --no-deps)..."
        & $PythonExe -m pip install -e . --no-deps
        if ($LASTEXITCODE -ne 0) {
            throw "Falló la sincronización de metadatos del paquete (código $LASTEXITCODE)."
        }
    }
    else {
        Write-Host "[1/6] Sincronización de .venv omitida por parámetro -OmitirActualizacionVenv."
    }

    # 3. Obtener la versión vigente desde Python
    Write-Host "[2/6] Consultando versión vigente del paquete..."
    $VersionSalida = & $PythonExe -c "from suministros_app import __version__; print(__version__)"
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo obtener la versión del paquete desde Python (código $LASTEXITCODE)."
    }
    $Version = ($VersionSalida | Select-Object -Last 1).Trim()
    if ([string]::IsNullOrWhiteSpace($Version)) {
        throw "La versión devuelta por Python está vacía."
    }
    Write-Host "      Versión detectada: v$Version"

    # 4. Generar icono con Pillow si no existe
    if (-not (Test-Path -LiteralPath $DirBuild)) {
        New-Item -ItemType Directory -Path $DirBuild -Force | Out-Null
    }

    if (-not (Test-Path -LiteralPath $RutaIcono)) {
        Write-Host "[3/6] Generando icono de la aplicación en build\app_icon.ico..."
        $CodigoIcono = @'
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ruta_salida = Path(sys.argv[1])
tamano = 256
imagen = Image.new("RGBA", (tamano, tamano), (0, 0, 0, 0))
dibujo = ImageDraw.Draw(imagen)

# Fondo corporativo azul con esquinas redondeadas
dibujo.rounded_rectangle([(12, 12), (244, 244)], radius=48, fill=(15, 76, 129, 255))
# Tarjeta interior clara simulando etiqueta de suministro
dibujo.rounded_rectangle([(44, 52), (212, 204)], radius=20, fill=(248, 250, 252, 255))
# Barras simulando código de barras / serial
barras = [
    (64, 78, 76, 166),
    (84, 78, 92, 166),
    (100, 78, 116, 166),
    (124, 78, 134, 166),
    (142, 78, 160, 166),
    (168, 78, 176, 166),
    (184, 78, 192, 166),
]
for caja in barras:
    dibujo.rectangle(caja, fill=(15, 23, 42, 255))
# Franja inferior de acento
dibujo.rounded_rectangle([(64, 178), (192, 190)], radius=6, fill=(14, 165, 233, 255))

imagen.save(
    ruta_salida,
    format="ICO",
    sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
'@
        & $PythonExe -c $CodigoIcono $RutaIcono
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $RutaIcono)) {
            throw "No se pudo generar el icono '$RutaIcono' con Pillow."
        }
    }
    else {
        Write-Host "[3/6] Icono existente detectado en build\app_icon.ico."
    }

    # 5. Ejecutar PyInstaller (--onedir --noconsole)
    Write-Host "[4/6] Compilando ejecutable con PyInstaller (--onedir --noconsole)..."
    $ArgumentosPyInstaller = @(
        "--onedir",
        "--noconsole",
        "--noconfirm",
        "--clean",
        "--specpath", $DirBuild,
        "--icon", $RutaIcono,
        "--name", "App_Suministros_Vacios",
        "--add-data", "$RutaTemplates;suministros_app/presentation/templates",
        "--add-data", "$RutaStatic;suministros_app/presentation/static",
        "--add-data", "$RutaAssets;suministros_app/infrastructure/excel/assets",
        "--copy-metadata", "suministros-app",
        "--collect-all", "zxingcpp",
        $RutaRunApp
    )
    & $PyInstallerExe @ArgumentosPyInstaller
    if ($LASTEXITCODE -ne 0) {
        throw "Falló la compilación con PyInstaller (código $LASTEXITCODE)."
    }

    if (-not (Test-Path -LiteralPath $RutaExe)) {
        throw "La compilación finalizó pero no se encontró el ejecutable esperado en '$RutaExe'."
    }

    # 6. Sincronizar .env hacia dist\App_Suministros_Vacios\.env sin imprimir su contenido
    $EnvOrigen = Join-Path $RaizProyecto ".env"
    $EnvDestino = Join-Path $DirDistApp ".env"
    if (Test-Path -LiteralPath $EnvOrigen) {
        Write-Host "[5/6] Sincronizando configuración .env en dist\App_Suministros_Vacios\.env..."
        $LineasOrigen = [System.IO.File]::ReadAllLines($EnvOrigen, [System.Text.Encoding]::UTF8)
        $LineasDestino = New-Object System.Collections.Generic.List[string]
        $ExcelDirActualizado = $false

        foreach ($Linea in $LineasOrigen) {
            if ($Linea -match '^\s*EXCEL_DIR\s*=') {
                $LineasDestino.Add("EXCEL_DIR=$RutaExcelDir")
                $ExcelDirActualizado = $true
            }
            else {
                $LineasDestino.Add($Linea)
            }
        }

        if (-not $ExcelDirActualizado) {
            $LineasDestino.Add("EXCEL_DIR=$RutaExcelDir")
        }

        $Utf8SinBom = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllLines($EnvDestino, $LineasDestino.ToArray(), $Utf8SinBom)
    }
    else {
        Write-Host "[5/6] No se encontró .env en la raíz del proyecto; se omite su sincronización."
    }

    # 7. Crear o actualizar acceso directo en el Escritorio
    if (-not $SinAccesoDirecto) {
        if (-not [string]::IsNullOrWhiteSpace($Escritorio) -and (Test-Path -LiteralPath $Escritorio)) {
            Write-Host "[6/6] Creando/actualizando acceso directo en el Escritorio..."
            $RutaAccesoDirecto = Join-Path $Escritorio "App Suministros Vacios.lnk"
            $Shell = New-Object -ComObject WScript.Shell
            $AccesoDirecto = $Shell.CreateShortcut($RutaAccesoDirecto)
            $AccesoDirecto.TargetPath = $RutaExe
            $AccesoDirecto.WorkingDirectory = $DirDistApp
            $AccesoDirecto.IconLocation = "$RutaExe,0"
            $AccesoDirecto.Description = "App Registro de Suministros Vacios v$Version"
            $AccesoDirecto.Save()
        }
        else {
            Write-Warning "No se pudo resolver la carpeta del Escritorio; se omitió la creación del acceso directo."
        }
    }
    else {
        Write-Host "[6/6] Creación de acceso directo omitida por parámetro -SinAccesoDirecto."
    }

    Write-Host "Compilación completada correctamente: App_Suministros_Vacios v$Version"
}
finally {
    Pop-Location
}
