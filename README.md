# App Suministros Vacíos

Aplicación web local en Python (**FastAPI**) para identificar el número de serie (`SERIAL`) de suministros de impresión (**Tóner**, **Unidad de imagen** y **Fusor**) mediante **fotografías** (individuales o en lotes de 50+ imágenes) o **pistola lectora de códigos de barras HID (USB / Bluetooth)**, y registrarlos automáticamente en Excel (`.xlsx`) conservando formato, bordes, encabezados y fórmulas de totales `=SUM(...)`.

## Características principales
- **Modo Pistola Lectora HID (USB / Bluetooth):**
  - **Captura global sin foco** (escanea desde cualquier punto de la pantalla) y auto-reenfoque automático, protegiendo campos de texto activos.
  - Limpieza automática de prefijos ANSI `(S)` / `S` y validación de seriales en servidor y cliente.
  - **Modo 2 pasos opcional** (escaneo secuencial de `PN` + `SERIAL`) y **Auto-guardar opcional** directamente en Excel.
  - Retroalimentación sonora diferenciada (Web Audio API) para lecturas exitosas, duplicados y errores.
- **Autocompletado `PN -> TIPO DE PRODUCTO`:** catálogo integrado de **7 números de parte (PN)** exactos con lista desplegable (`datalist`) y clasificación automática del tipo de suministro.
- **Reconocimiento 100% local por fotografía:** lectura de códigos de barras 1D/2D (`zxing-cpp` + `OpenCV`) y OCR (`Tesseract 5.5` vía `pytesseract`), incluyendo limpieza automática de prefijos ANSI `(S)` / `S`.
- **Carga individual y por lotes (50+ fotos):** cola concurrente con barra de progreso, tabla de revisión editable, visor ampliado (*Lightbox*) de cada fotografía y registro masivo en una sola escritura.
- **Gestión segura de Excel (`.xlsx`):**
  - Generación automática del archivo diario `Suministros_Vacios_HVQ_DD-MM-YYYY.xlsx`.
  - Actualización condicional de fecha actual en columna `B`, `CANT = 1` por defecto y respaldo automático previo en `Suministros_Vacios/_respaldos/`.
  - Expansión automática de filas antes de la fila de totales preservando estilos `B:K`, datos base `B:G` y actualizando `=SUM(K9:K{última})`.
  - Botón de limpieza segura de hoja `SP` (con respaldo previo y actualización inmediata de indicadores).
- **Ejecución de escritorio oculta y ciclo de vida:** ejecutable `.exe` sin ventana de consola (con registro rotativo en `logs/app.log`), auto-apagado seguro tras 8 s al cerrar el navegador (tolerante a recargas `F5` y múltiples pestañas), botón discreto **Salir** en la cabecera e instancia única en Windows.
- **Seguridad (OWASP):** validación de imágenes por *magic bytes* (JPEG/MPO/PNG/WEBP), defensa contra *Excel Formula Injection* y *Path Traversal*, ejecución estrictamente local en `127.0.0.1`, cabeceras HTTP seguras (`CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`) y token criptográfico efímero en RAM para el control de cierre.

## Requisitos
- **Python 3.11+**
- **Tesseract OCR** instalado (por defecto en `C:\Program Files\Tesseract-OCR\tesseract.exe`)

## Instalación y ejecución
```powershell
# 1. Crear y activar entorno virtual
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

# 2. Configurar variables locales (datos de contacto y rutas)
Copy-Item .env.example .env
# Edita .env con tus datos operativos (PLANTILLA_SP, PLANTILLA_CONTACTO, etc.)

# 3. Iniciar aplicación local
.\.venv\Scripts\python.exe run_app.py
```

Abre en tu navegador: **`http://127.0.0.1:8000`**

## Compilar ejecutable `.exe` (Windows)
```powershell
# Compilar ejecutable sin consola y actualizar acceso directo
.\scripts\compilar_exe.ps1

# Opciones disponibles:
#   -OmitirActualizacionVenv  Omite la actualización de dependencias en .venv
#   -SinAccesoDirecto         No crea ni actualiza el acceso directo en el Escritorio
.\scripts\compilar_exe.ps1 -OmitirActualizacionVenv -SinAccesoDirecto
```

## Pruebas y calidad
```powershell
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\pytest.exe -v
```
