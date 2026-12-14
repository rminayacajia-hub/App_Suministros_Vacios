# 03 — Propuesta Arquitectónica y Plan de Implementación

**Proyecto:** `App_Suministros_Vacios` — Identificación de Seriales de Suministros Vacíos y Registro en Excel  
**Modo de proyecto:** *Greenfield* (Proyecto Nuevo)  
**Responsable:** Subagente `@orquestador`  
**Estado:** Pendiente de aprobación en **Compuerta Humana 1**

---

## 1. Resumen Ejecutivo de la Arquitectura Recomendada

Para cumplir con los requerimientos funcionales (`RF-01` a `RF-10`) y no funcionales (`RNF-01` a `RNF-06`) identificados en [`docs/01-requerimientos-e-historias.md`](01-requerimientos-e-historias.md), se recomienda una arquitectura modular en **Python 3.11** basada en **Arquitectura Limpia / Hexagonal (Ports & Adapters)** y principios **SOLID**, ejecutada como **Aplicación Web Local (`http://127.0.0.1:8000`)**.

Las 3 decisiones arquitectónicas clave son:
1. **Persistencia Excel (`.xls` BIFF8 fiel al 100%):** Interfaz `IRepositorioExcel` con adaptador primario **`pywin32` (Microsoft Excel COM Automation)** para manipular el `.xls` nativo en Windows preservando intactos el logo incrustado (`MSODRAWING`), los bordes (`b1111`), el formato de fecha (`d-mmm-yy`), la fórmula `=SUM(...)` y la Tabla Dinámica de `Hoja1`; complementado con un adaptador **`openpyxl`** para `.xlsx` (si el usuario decide migrar o para pruebas automatizadas aisladas).
2. **Reconocimiento Híbrido Desacoplado:** Interfaz `IExtractorSuministro` (*Strategy*) con un pipeline **100% local y gratuito por defecto** (`OpenCV` + `zxing-cpp` para códigos de barras 1D/DataMatrix/QR + `Tesseract 5.5` ya instalado + parser heurístico de etiquetas Lexmark/tóner/unidad de imagen/fusor), y un **adaptador opcional de IA Visión (`google-genai`)** activable únicamente mediante `.env` para fotos borrosas o difíciles.
3. **Interfaz Web Local Moderna:** **FastAPI + HTML5/CSS3/JS Vanilla (responsive)** en lugar de Streamlit, garantizando un flujo ágil de <=3 clics (subir foto -> validar/corregir serial -> registrar), soporte de cámara/drag & drop, tabla en vivo de la hoja `SP` y compatibilidad total con auditoría E2E en navegador real (`@qa-frontend`).

---

## 2. Stack Tecnológico y Fuentes Oficiales Validadas

Todas las librerías, versiones y estándares han sido verificados contra documentación oficial y registros vigentes (diciembre 2026):

| Capa / Rol | Tecnología Recomendada | Versión Estable Verificada | Fuente Oficial Validada | Justificación Técnica |
| :--- | :--- | :---: | :--- | :--- |
| **Runtime** | Python | `3.11.9` *(instalado)* | [docs.python.org/3.11](https://docs.python.org/3.11/) | Ya instalado y verificado en el entorno local. |
| **Backend Web / API** | `fastapi` (+ `uvicorn`, `python-multipart`, `pydantic-settings`) | `0.165.2` | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/) / [PyPI](https://pypi.org/project/fastapi/) | Tipado fuerte con Pydantic, manejo nativo de `UploadFile`, ligero y fácil de probar con `TestClient`. |
| **Excel `.xls` (BIFF8)** | `pywin32` (Microsoft Excel COM) | `312` | [github.com/mhammond/pywin32](https://github.com/mhammond/pywin32) / [PyPI](https://pypi.org/project/pywin32/) | Único mecanismo en Python sobre Windows que preserva `MSODRAWING`, bordes, fórmulas BIFF8 y Tabla Dinámica en `.xls`. |
| **Excel `.xlsx` (Alternativo / Tests)** | `openpyxl` | `3.1.5` | [openpyxl.readthedocs.io](https://openpyxl.readthedocs.io/) / [PyPI](https://pypi.org/project/openpyxl/) | Estándar oficial para OOXML `.xlsx`. *(No soporta `.xls` BIFF8; útil si se opta por `.xlsx` o en pruebas aisladas).* |
| **Códigos de barras / 2D** | `zxing-cpp` | `2.1.0` *(PyPI)* | [github.com/zxing-cpp/zxing-cpp](https://github.com/zxing-cpp/zxing-cpp) / [PyPI](https://pypi.org/project/zxing-cpp/) | Decodifica Code 128, Code 39, QR y **DataMatrix** (muy común en etiquetas Lexmark) en Windows sin DLLs externas de ZBar. |
| **Preprocesamiento de Imagen** | `opencv-python-headless` + `Pillow` | `5.1.0.95` / `13.0.0` | [PyPI opencv-python-headless](https://pypi.org/project/opencv-python-headless/) / [PyPI pillow](https://pypi.org/project/pillow/) | Mejora de contraste (CLAHE), binarización adaptativa, rotación y validación de imagen/magic bytes. |
| **OCR Local** | `pytesseract` + Tesseract OCR | `0.3.13` / `5.5.0` *(instalado)* | [PyPI pytesseract](https://pypi.org/project/pytesseract/) | Aprovecha `C:\Program Files\Tesseract-OCR\tesseract.exe` (`eng`, `spa`, `osd`) ya instalado; 100% offline. |
| **IA Visión (Opcional)** | `google-genai` (Gemini Vision) | Oficial vigente | [googleapis.github.io/python-genai](https://googleapis.github.io/python-genai/) / [PyPI](https://pypi.org/project/google-genai/) | Adaptador opcional detrás de `IExtractorSuministro` (activado solo si existe `GEMINI_API_KEY` en `.env`). |
| **Calidad y Pruebas** | `pytest` + `httpx` + `ruff` | Estables vigentes | [docs.pytest.org](https://docs.pytest.org/) / [docs.astral.sh/ruff](https://docs.astral.sh/ruff/) | Suite unitaria/integración rápida y linter/formateador estándar Python. |
| **Estándares de Seguridad** | OWASP File Upload & CSV Injection | Vigentes | [File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) · [WSTG CSV Injection](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side_Testing/12-CSV_Injection) | Validación estricta de imágenes subidas y sanitización de fórmulas maliciosas en celdas Excel. |

---

## 3. Análisis Técnico de Alternativas Clave

### 3.1 Manejo del archivo `.xls` (BIFF8): `pywin32` COM vs. `openpyxl` vs. `xlutils`

| Enfoque | Preserva `.xls` BIFF8 | Preserva Logo (`MSODRAWING`) | Preserva Tabla Dinámica (`Hoja1`) | Preserva Bordes y Fórmulas | Pros / Contras |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`pywin32` (Excel COM) — Recomendado** | Sí (100%) | Sí (100%) | Sí (y permite `RefreshAll()`) | Sí (100%) | **Pro:** Fidelidad absoluta porque usa el propio motor de Microsoft Excel ya instalado en Windows. **Contra:** Solo Windows con Excel instalado; requiere manejo limpio de instancias COM (`CoInitialize`/`Quit`) y detección de archivo abierto. |
| **`openpyxl` (Migrando a `.xlsx`)** | No (solo `.xlsx`) | Sí (en `.xlsx`) | Parcial (solo preserva caché, no refresca) | Sí (en `.xlsx`) | **Pro:** 100% multiplataforma, rápido, sin dependencias COM. **Contra:** `openpyxl` lanza `InvalidFileException` con `.xls` (documentación oficial); exige convertir la plantilla operativa a `.xlsx`. |
| **`xlrd` + `xlwt` + `xlutils.copy`** | Sí | **NO (los elimina)** | **NO (la destruye)** | Parcial | **Descartado:** Según documentación oficial de `xlutils`, descarta objetos de dibujo (`MSODRAWING`) y Tablas Dinámicas al guardar. |

> **Decisión arquitectónica:** Implementar el puerto `IRepositorioExcel` con **`AdaptadorExcelComXls`** (`pywin32`) como adaptador principal para `.xls` y **`AdaptadorExcelOpenpyxlXlsx`** (`openpyxl`) como adaptador alternativo para `.xlsx`. La fábrica elige automáticamente el adaptador según la extensión del archivo seleccionado en `Suministros_Vacios/`.

### 3.2 Extracción de Seriales: Estrategia Híbrida Desacoplada

Las etiquetas de suministros Lexmark (evidenciadas por los PNs `78C4UK0`, `50F4U00`, `56F4U00` hallados en `Hoja1`) y otros fabricantes suelen incluir:
- Códigos de barras 1D (**Code 128**, **Code 39**) y 2D (**DataMatrix** / **QR**) que codifican el `S/N` y/o `P/N`.
- Texto impreso junto a prefijos como `S/N`, `SN`, `Serial`, `Serial No`, `P/N`, `PN`, `Part No`.

El pipeline (`ServicioReconocimientoSuministro`) ejecutará en cascada:
1. **Preprocesamiento (`OpenCV`):** Corrección de orientación EXIF, escala de grises, ecualización adaptativa (CLAHE), nitidez y generación de variantes (original, alto contraste, rotaciones `90°/180°/270°`).
2. **Paso 1 — Decodificación de Código de Barras (`zxing-cpp`):** Rápida y de precisión casi determinista (~99% si el código es visible). Extrae todos los símbolos 1D/2D y sus coordenadas.
3. **Paso 2 — OCR Local (`Tesseract 5.5` vía `pytesseract`):** Extrae el texto impreso (`--oem 3 --psm 6`, idiomas `eng+spa`) para capturar prefijos (`S/N:`, `P/N:`, `Toner`, `Imaging Unit`, `Fuser`).
4. **Paso 3 — Parser Heurístico de Dominio (`ParserEtiquetaSuministro`):**
   - Cruza resultados de códigos de barras + OCR.
   - Separa `SERIAL` (ej. alfanumérico largo cercano a `S/N` o código de barras principal distinto del `PN`) de `PN` (patrones tipo Lexmark `[0-9A-Z]{7}` como `78C4UK0` o texto tras `P/N`).
   - Infiera `TIPO DE PRODUCTO` (`Tóner`, `Unidad de imagen`, `Fusor`) por palabras clave en la etiqueta o tabla de prefijos PN configurable.
   - Devuelve `ResultadoExtraccion(serial_principal, candidatos[], tipo_sugerido, pn_sugerido, metodo, confianza)`.
5. **Paso 4 — Respaldo Opcional IA Visión (`AdaptadorGeminiVision`):** Solo se invoca si está configurado `GEMINI_API_KEY` en `.env` y el usuario activa el modo híbrido o pulsa *"Mejorar con IA"* ante baja confianza (<0.70). **Sin API key, la app opera 100% offline.**

### 3.3 Interfaz de Usuario: FastAPI + UI HTML/CSS/JS vs. Streamlit

| Criterio | FastAPI + HTML5/CSS3/JS Vanilla (Recomendado) | Streamlit |
| :--- | :--- | :--- |
| **Flujo en <= 3 clics (`RNF-04`)** | Control total de UX: *drag & drop*, preview inmediata, edición inline de serial y confirmación sin recargar la página. | Re-ejecuta todo el script Python en cada interacción; gestionar confirmaciones de duplicados y estado de archivos subidos es más frágil. |
| **QA Visual y E2E (`@qa-frontend`)** | DOM semántico estable (`data-testid`), consola JS limpia, fácil automatización en navegador real. | DOM dinámico complejo generado por React interno con WebSockets. |
| **Desacoplamiento SOLID** | API REST clara (`/api/archivos`, `/api/escanear`, `/api/registrar`) separada de la vista. | Tiende a mezclar estado de UI con lógica de negocio. |

---

## 4. Arquitectura de Software y Estructura de Carpetas (SOLID)

```mermaid
flowchart LR
    subgraph Presentacion["Capa de Presentación (FastAPI + UI Web)"]
        UI["HTML/CSS/JS (static/ & templates/)"]
        API["Rutas FastAPI (api/routes.py)"]
    end

    subgraph Aplicacion["Capa de Aplicación (Casos de Uso)"]
        UC1["EscanearSuministroUseCase"]
        UC2["RegistrarSuministroUseCase"]
        UC3["ConsultarHojaSpUseCase"]
    end

    subgraph Dominio["Capa de Dominio (Puertos y Entidades)"]
        ENT["Entidades: SuministroEscaneado, FilaSP, ResultadoRegistro"]
        PORT1["<<interface>> IExtractorSuministro"]
        PORT2["<<interface>> IRepositorioExcel"]
        VAL["Servicios de Dominio: ParserEtiqueta, SanitizadorExcel"]
    end

    subgraph Infraestructura["Capa de Infraestructura (Adaptadores)"]
        AD1["ExtractorLocalBarcodeOcr (zxing-cpp + Tesseract)"]
        AD2["ExtractorGeminiVision (Opcional .env)"]
        AD3["AdaptadorExcelComXls (pywin32)"]
        AD4["AdaptadorExcelOpenpyxlXlsx (openpyxl)"]
        SEC["ValidadorArchivoImagen + GestorRespaldos"]
    end

    UI --> API
    API --> UC1 & UC2 & UC3
    UC1 --> PORT1 & VAL & SEC
    UC2 --> PORT2 & VAL & SEC
    UC3 --> PORT2
    PORT1 -.-> AD1 & AD2
    PORT2 -.-> AD3 & AD4
```

### Estructura de Carpetas Propuesta

```text
App_Suministros_Vacios/
├── .env.example                      # Plantilla de variables (sin secretos)
├── .gitignore                        # Excluye .venv, .env, __pycache__, respaldos, tmp
├── pyproject.toml                    # Dependencias, configuración de ruff y pytest
├── run_app.py                        # Punto de entrada: levanta Uvicorn en 127.0.0.1:8000 y abre navegador
├── Suministros_Vacios/               # Carpeta operativa de archivos Excel
│   ├── Suministros_Vacios_HVQ_ 24-11-2026.xls
│   └── _respaldos/                   # Creada automáticamente con copias .bak antes de escribir
├── src/
│   └── suministros_app/
│       ├── __init__.py
│       ├── config.py                 # Settings con pydantic-settings (.env)
│       ├── domain/                   # Dominio puro (sin dependencias externas)
│       │   ├── entities.py           # SuministroEscaneado, FilaRecoleccion, TipoSuministro
│       │   ├── exceptions.py         # Errores de dominio (ArchivoBloqueadoError, SerialDuplicadoError, etc.)
│       │   ├── ports.py              # Interfaces (Protocol/ABC): IExtractorSuministro, IRepositorioExcel
│       │   ├── parser_etiqueta.py    # Heurísticas/regex de S/N, P/N y tipo de suministro
│       │   └── sanitizador.py        # Defensa OWASP Formula Injection + normalización de seriales
│       ├── application/              # Casos de uso (orquestación SRP)
│       │   ├── escanear_suministro.py
│       │   ├── registrar_suministro.py
│       │   └── listar_registros.py
│       ├── infrastructure/           # Adaptadores concretos
│       │   ├── security/
│       │   │   ├── validador_imagen.py   # Magic bytes, MIME, tamaño <= 15 MB, Pillow verify()
│       │   │   └── validador_rutas.py    # Prevención de Path Traversal hacia Suministros_Vacios/
│       │   ├── vision/
│       │   │   ├── preprocesador_cv.py   # OpenCV (CLAHE, rotaciones, binarización)
│       │   │   ├── extractor_local.py    # zxing-cpp + pytesseract (Tesseract 5.5)
│       │   │   ├── extractor_gemini.py   # Opcional vía google-genai si GEMINI_API_KEY está presente
│       │   │   └── extractor_compuesto.py # Orquesta Local -> (Opcional IA)
│       │   └── excel/
│       │       ├── gestor_respaldos.py   # Backup automático con timestamp + SHA-256
│       │       ├── adaptador_com_xls.py  # Manipulación fiel de .xls (BIFF8) vía pywin32
│       │       ├── adaptador_openpyxl.py # Manipulación de .xlsx vía openpyxl
│       │       └── factory.py            # Selecciona adaptador según extensión
│       └── presentation/             # Capa Web Local (FastAPI)
│           ├── main.py               # App FastAPI, middlewares, manejo de errores
│           ├── schemas.py            # DTOs Pydantic de entrada/salida
│           ├── routes.py             # Endpoints REST (/api/v1/...)
│           ├── templates/
│           │   └── index.html        # UI limpia responsive en español
│           └── static/
│               ├── styles.css
│               └── app.js
├── tests/                            # Suite de pruebas (@tester)
│   ├── unit/
│   ├── integration/
│   └── fixtures/
└── docs/                             # Documentación de arquitectura y estado
```

---

## 5. Estrategia Exacta de Escritura e Incremento de Filas en `Suministros_Vacios\*.xls`

Basada en la estructura binaria verificada por `@analista` (`Hoja SP`, encabezados en fila `8`, filas iniciales `9..16`, fila de totales en fila `17` con `K17 = SUM(K9:K16)`):

1. **Validación de ruta y existencia:** Resolver ruta canónica (`Path.resolve()`) y verificar estrictamente que pertenece a `Suministros_Vacios/` y tiene extensión `.xls` o `.xlsx`.
2. **Verificación de bloqueo de archivo (`RNF-06`):** Intentar abrir el archivo en modo lectura/escritura exclusiva (`os.open` / `open(..., 'r+b')`) antes de invocar COM. Si otro proceso (ej. Microsoft Excel abierto por el usuario) mantiene un lock, lanzar `ArchivoBloqueadoError` y mostrar en la UI un aviso claro: *"El archivo está abierto en Excel. Ciérralo y vuelve a intentar."*
3. **Respaldo automático obligatorio (`RF-09`):** Antes de cualquier modificación, copiar el archivo original a `Suministros_Vacios/_respaldos/{nombre}_{YYYYMMDD_HHMMSS}.xls` (con retención configurable, ej. últimos 30 respaldos) y registrar su SHA-256.
4. **Apertura segura vía COM (`AdaptadorExcelComXls`):**
   - `pythoncom.CoInitialize()` en hilo dedicado / bloque `try...finally`.
   - Instanciar `DispatchEx("Excel.Application")` aislado (`Visible = False`, `DisplayAlerts = False`, `ScreenUpdating = False`) para no interferir con otras ventanas de Excel del usuario.
   - Abrir el libro y seleccionar la hoja `SP`.
5. **Localización dinámica de la fila de totales (`fila_total`):**
   - Recorrer desde la fila `9` hacia abajo buscando la primera celda en columna `K` cuya fórmula (`.Formula`) comience con `=SUM(` (inicialmente fila `17`).
   - Esto garantiza que el algoritmo funcione tanto en el archivo inicial (`fila_total = 17`) como cuando el archivo ya tenga `25`, `50` o `200` filas.
6. **Verificación de duplicados (`RF-08`):**
   - Leer `H9:H{fila_total - 1}` normalizados (`strip().upper()`).
   - Si el `SERIAL` ya existe y `permitir_duplicado` es `False`, cerrar sin guardar y retornar `409 Conflict` con el número de fila donde ya figura, para que el usuario confirme o cancele en la UI.
7. **Búsqueda de primera fila disponible o expansión automática (`RF-06`, `RF-07`):**
   - Buscar el menor índice `r` en `[9 .. fila_total - 1]` donde `H{r}` esté vacía (`None` o `""`).
   - **Caso A (hay fila libre `r`):** Escribir directamente en la fila `r`.
   - **Caso B (todas las filas ocupadas):**
     1. Insertar una fila completa en la posición `fila_nueva = fila_total` (`ws.Rows(fila_total).Insert(Shift=xlDown)`), desplazando la fila de totales a `fila_total + 1`.
     2. Clonar formato íntegro de `B{fila_nueva - 1}:K{fila_nueva - 1}` hacia `B{fila_nueva}:K{fila_nueva}` (`Copy` + `PasteSpecial(Paste=xlPasteFormats)`) e igualar `RowHeight`.
     3. Copiar los valores fijos de recolección de `B{fila_nueva - 1}:G{fila_nueva - 1}` hacia `B{fila_nueva}:G{fila_nueva}` (Fecha, SP, Contacto, Teléfono, Dirección, Ciudad), limpiando `H:K` de la fila nueva.
     4. Actualizar la fórmula de totales en `K{fila_total + 1}` a `=SUM(K9:K{fila_nueva})`.
8. **Escritura sanitizada de campos:**
   - Sanitizar todos los textos contra **OWASP Formula Injection** (si inicia con `=`, `+`, `-`, `@`, `\t`, `\r`, `\n`, rechazar o prefijar comilla simple `'`).
   - Escribir `H{fila}` (`SERIAL` como texto explícito `NumberFormat = "@"`), y si el usuario los confirma: `I{fila}` (`TIPO DE PRODUCTO`), `J{fila}` (`PN`), `K{fila}` (`CANT` numérico entero >= 1).
9. **Refresco opcional de Tabla Dinámica (`Hoja1`):**
   - Si la opción `EXCEL_REFRESH_PIVOT=true` está activa y `Hoja1` contiene `PivotTables`, invocar `pt.RefreshTable()` / `wb.RefreshAll()` antes de `wb.Save()`.
10. **Cierre garantizado:** En `finally`, ejecutar `wb.Close(SaveChanges=False)` (si hubo error), `excel.Quit()` y `pythoncom.CoUninitialize()` para evitar procesos `EXCEL.EXE` huérfanos en Windows.

---

## 6. Controles de Ciberseguridad (Diseño Seguro)

1. **Validación de Carga de Imágenes ([OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)):**
   - Lista blanca estricta de extensiones (`.jpg`, `.jpeg`, `.png`, `.webp`) y verificación real por **magic bytes** + `Pillow.Image.verify()` (nunca confiar en `Content-Type` ni en el nombre de archivo del cliente).
   - Tamaño máximo estricto (`15 MB`), límite de megapíxeles (`Image.MAX_IMAGE_PIXELS` para evitar *decompression bombs*).
   - Procesamiento en memoria o en directorio temporal con nombre UUID aleatorio (eliminado tras el escaneo).
2. **Defensa contra Inyección de Fórmulas en Excel ([OWASP CSV Injection](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side_Testing/12-CSV_Injection)):**
   - Validar que `SERIAL` y `PN` solo contengan caracteres alfanuméricos y separadores seguros (`A-Z`, `0-9`, `-`, `_`, `/`, `.`) sin iniciar por `=`, `+`, `-`, `@`, `\t`, `\r`, `\n`.
3. **Prevención de Path Traversal:**
   - El selector de archivos Excel solo acepta nombres base (sin `..`, `/`, `\`) que existan directamente dentro de `Suministros_Vacios/` validado con `Path.resolve().is_relative_to(...)`.
4. **Exposición Local y Secretos:**
   - El servidor Uvicorn escucha estrictamente en **`127.0.0.1`** (nunca `0.0.0.0`).
   - Claves API opcionales (ej. `GEMINI_API_KEY`) únicamente en `.env` (excluido en `.gitignore`), jamás en código ni en respuestas al frontend.

---

## 7. Hoja de Ruta Incremental por Fases

### Fase 1 — Núcleo Operativo Local (MVP Completo)
- Inicialización del proyecto (`pyproject.toml`, `.gitignore`, `.env.example`, entorno `.venv`).
- Capa de Dominio (`entities`, `ports`, `parser_etiqueta`, `sanitizador`).
- Seguridad de archivos (`validador_imagen`, `validador_rutas`) y `gestor_respaldos`.
- Adaptadores Excel: `AdaptadorExcelComXls` (`.xls` BIFF8) + `AdaptadorExcelOpenpyxlXlsx` (`.xlsx`).
- Motor de reconocimiento **100% local**: `OpenCV` + `zxing-cpp` + `Tesseract 5.5` (`pytesseract`).
- Backend FastAPI + UI Web local responsive (carga de foto, previsualización, edición/confirmación de `SERIAL`/`TIPO DE PRODUCTO`/`PN`/`CANT`, alerta de duplicados, tabla en vivo de la hoja `SP`).
- Suite de pruebas unitarias e integración (`@tester`) + QA Visual/E2E en navegador real (`@qa-frontend`) + Auditoría de seguridad (`@seguridad`) + Revisión SOLID (`@revisor`).

### Fase 2 — Calibración con Etiquetas Reales y Modo Híbrido IA (Opcional)
- Ajuste fino de reglas de `parser_etiqueta.py` con 2–3 fotos reales de etiquetas de tóner, unidad de imagen y fusor (ej. Lexmark).
- Activación del adaptador opcional `ExtractorGeminiVision` (`google-genai`) configurable desde `.env` para fotos con baja legibilidad.
- Botón de *"Reanalizar con IA"* y captura directa desde cámara del equipo/móvil en red local controlada (si el usuario lo requiere).

### Fase 3 — Productividad por Lotes y Mantenimiento
- Carga múltiple (*batch*) de varias fotos con cola de revisión rápida.
- Refresco automático configurable de la Tabla Dinámica en `Hoja1` y exportación de log de sesión.
- Script de arranque en un clic (`Iniciar_App_Suministros.bat`) para el operador.

---

## 8. Decisiones Abiertas para Confirmación en Compuerta Humana 1

Antes de crear archivos de código o instalar dependencias, confirma por favor:

1. **Formato del Excel de salida:**
   - **Opción A (Recomendada):** Mantener el archivo nativo **`.xls` (BIFF8)** usando **Microsoft Excel COM (`pywin32`)**, preservando el 100% del logo, formato, fórmula `=SUM(...)` y Tabla Dinámica en `Hoja1`.
   - **Opción B:** Convertir la plantilla a **`.xlsx`** y operarla con `openpyxl`.
2. **Motor de extracción inicial:**
   - **Opción A (Recomendada para Fase 1):** **100% Local y sin costo** (`zxing-cpp` + `OpenCV` + `Tesseract 5.5` ya instalado), dejando preparada la interfaz para añadir IA Visión en Fase 2.
   - **Opción B:** Activar desde Fase 1 el modo híbrido con **Gemini Vision (`google-genai`)** (requiere que configures tu `GEMINI_API_KEY` en `.env`).
3. **Campos a registrar en la hoja `SP`:**
   - ¿Confirmas que además de `H` (**`SERIAL`**), la UI permita pre-llenar/confirmar **`I` (`TIPO DE PRODUCTO`: Tóner / Unidad de imagen / Fusor)**, **`J` (`PN`)** y **`K` (`CANT`, por defecto `1`)**, dejando `I/J` opcionales si no se desean llenar?
4. **Refresco de Tabla Dinámica (`Hoja1`):**
   - ¿Deseas que al guardar en `SP` se refresque automáticamente la Tabla Dinámica de `Hoja1` (`RefreshAll`) o prefieres mantenerla intacta hasta refresco manual?
5. **Autorización para instalar dependencias en `.venv`:**
   - ¿Autorizas crear el entorno virtual `.venv` e instalar las dependencias validadas de la Fase 1 (`fastapi[standard]`, `pywin32`, `openpyxl`, `zxing-cpp`, `opencv-python-headless`, `pytesseract`, `pillow`, `pydantic-settings`, `pytest`, `ruff`)?
