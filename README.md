# App Suministros Vacíos

Aplicación web local en Python (**FastAPI**) para identificar el número de serie (`SERIAL`) de suministros de impresión (**Tóner**, **Unidad de imagen** y **Fusor**) a partir de fotografías individuales o en lotes de 50+ imágenes, y registrarlos automáticamente en Excel (`.xlsx`) conservando formato, bordes, encabezados y fórmulas de totales `=SUM(...)`.

## Características principales
- **Reconocimiento 100% local:** lectura de códigos de barras 1D/2D (`zxing-cpp` + `OpenCV`) y OCR (`Tesseract 5.5` vía `pytesseract`), incluyendo limpieza automática de prefijos ANSI `(S)` / `S`.
- **Carga individual y por lotes (50+ fotos):** cola concurrente con barra de progreso, tabla de revisión editable, visor ampliado (*Lightbox*) de cada fotografía y registro masivo en una sola escritura.
- **Gestión segura de Excel (`.xlsx`):**
  - Generación automática del archivo diario `Suministros_Vacios_HVQ_DD-MM-YYYY.xlsx`.
  - Actualización condicional de fecha actual en columna `B`, `CANT = 1` por defecto y respaldo automático previo en `Suministros_Vacios/_respaldos/`.
  - Expansión automática de filas antes de la fila de totales preservando estilos `B:K`, datos base `B:G` y actualizando `=SUM(K9:K{última})`.
  - Botón de limpieza segura de hoja `SP` (con respaldo previo y actualización inmediata de indicadores).
- **Seguridad (OWASP):** validación de imágenes por *magic bytes* (JPEG/MPO/PNG/WEBP), defensa contra *Excel Formula Injection* y *Path Traversal*, y ejecución estrictamente local en `127.0.0.1`.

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

## Pruebas y calidad
```powershell
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\pytest.exe -v
```
