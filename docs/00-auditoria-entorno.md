# 00 — Auditoría de Entorno y Artefactos Existentes

**Fecha de auditoría:** 2026-12-14  
**Workspace:** `<ruta-local>/App_Suministros_Vacios`  
**Responsable:** Subagente `@analista`

---

## 1. Clasificación del Proyecto

- **Modo detectado:** **Proyecto Nuevo (*Greenfield*)**.
- **Evidencia:** El workspace no contiene código fuente, manifiestos de dependencias (`pyproject.toml`, `requirements.txt`, `package.json`, `composer.json`), pruebas automatizadas ni repositorio Git inicializado.
- **Elementos presentes en el workspace:**
  - `AGENTS.md` (7,551 bytes) y `.antigravity/agents/*.md` (8 archivos de configuración multi-agente).
  - `.vscode/settings.json` (316 bytes).
  - `Suministros_Vacios/Suministros_Vacios_HVQ_ 24-11-2026.xls` (747,008 bytes — archivo Excel operativo de destino).
- **Calibración de agentes:** Al ser un proyecto *Greenfield*, no se requiere calibración *Brownfield* inmediata; se recomendará ajustar comandos de lint/test tras la aprobación del stack en la Compuerta Humana 1.

---

## 2. Auditoría de Configuración y Herramientas del Entorno

### 2.1 Archivos de control y configuración
| Archivo / Directorio | Estado | Observaciones |
| :--- | :--- | :--- |
| `.git/` | **No existe** | El directorio no está inicializado como repositorio Git (`git version 2.56.1.windows.2` sí está instalado en el sistema). |
| `.gitignore` | **No existe** | Pendiente de creación tras Compuerta Humana 1 (deberá excluir `.venv/`, `__pycache__/`, `.env`, archivos temporales, respaldos locales). |
| `.env.example` | **No existe** | Pendiente de creación si se integra API de IA de visión o configuración por variables de entorno. |
| `.vscode/settings.json` | **Existe** | Configurado con `antigravity.agent.terminal.autoApprove: false`, `denyList` (`git push --force`, `git push -f`, `git reset --hard`, `rm -rf`) y `allowList` (`git status`, `git diff`, `git log`). |

### 2.2 Herramientas y runtimes instalados (verificados)
| Herramienta | Versión / Estado | Ruta / Detalle |
| :--- | :--- | :--- |
| **Sistema Operativo** | Windows (PowerShell 5.1) | Nota: el perfil de PowerShell intenta cargar un script en OneDrive que arroja `UnauthorizedAccessException` no bloqueante en consola. |
| **Python** | `3.11.9` | `<ruta-python>` — Entorno base limpio (`pip 24.0`, `setuptools 65.5.0`). Sin paquetes adicionales instalados. |
| **Node.js / npm** | `v24.14.1` / `11.11.0` | `C:\Program Files\nodejs\node.exe` |
| **Tesseract OCR** | `v5.5.0.20241111` | `C:\Program Files\Tesseract-OCR\tesseract.exe`. Idiomas instalados: `eng`, `spa`, `osd`, `script\Latin`. |
| **Git** | `2.56.1.windows.2` | Instalado globalmente; repositorio local no inicializado. |
| **Microsoft Excel** | **Instalado (COM registrado)** | CLSID `{00024500-0000-0000-C000-000000000046}` registrado en el equipo. **Nota de sandbox:** La instanciación de COM desde el sandbox del agente devuelve `HRESULT 0x80070005 (E_ACCESSDENIED)`, pero es operable en sesión normal del usuario en Windows. |
| **LibreOffice** | **No encontrado** | No existe en `C:\Program Files\LibreOffice\program\soffice.exe`. |

---

## 3. Inspección Profunda del Archivo Excel de Destino (Solo Lectura)

- **Ruta verificada:** `Suministros_Vacios\Suministros_Vacios_HVQ_ 24-11-2026.xls` *(nótese el espacio antes de `24-11-2026`)*.
- **Tamaño:** `747,008 bytes` (~729.5 KB).
- **SHA-256 (integridad verificada sin modificaciones):** `72D3FEBC36605AD3834613B863E32F46AED01CDA65678308565C16E373F4DF67`.
- **Magic bytes (primeros 16 bytes):** `D0 CF 11 E0 A1 B1 1A E1 00 00 00 00 00 00 00 00`.
- **Formato real:** **OLE2 Compound Document / Excel 97-2003 BIFF8 (`.xls`)**.
- **Streams OLE2 internos:** `Workbook` (735,245 bytes), `_SX_DB_CUR` / `0001` (caché de Tabla Dinámica), `SummaryInformation`, `DocumentSummaryInformation`, `CompObj`.

### 3.1 Hojas detectadas (2 hojas visibles)

#### Hoja 1: `SP` (Hoja principal de registro)
- **Dimensiones utilizadas:** Filas `1..24`, Columnas `B..M` (`0-based: r=0..24, c=1..13`).
- **Elementos gráficos incrustados:** 1 registro `MSODRAWING` (con `MSODRAWINGGROUP` global de 8,224 bytes — imagen/logo incrustado).
- **Celdas combinadas:**
  - `B6:K6` → `"CONTROL RECOLECCION PARTES Y SUMINISTROS"`.
- **Leyendas en cabecera superior:**
  - `I1`: `"Parte"`
  - `H2`: `"Sombrear de este color de manera intercalada si la direccion de recolecta cambia"`
  - `I2`: `"Suministro"`
- **Fila de encabezados de tabla: Fila 8 (`B8:K8`)** (con bordes completos `b1111` y color de relleno `bg44`):

| Columna | Celda | Encabezado literal | Contenido actual (Filas 9–16) | Formato / Notas |
| :---: | :---: | :--- | :--- | :--- |
| **B** | `B8` | `FECHA DE SOLICITUD DE RECOLECCCION` *(sic)* | `46350` (`24-Nov-26`) | Formato custom `194`: `[$-409]d-mmm-yy;@` |
| **C** | `C8` | `SP` | `<Sitio / Cliente>` | Texto con bordes `b1111` |
| **D** | `D8` | `CONTACTO` | `<Contacto Responsable>` | Texto con bordes `b1111` |
| **E** | `E8` | `TELEFONO` | `<Teléfono de contacto>` | Texto con bordes `b1111` |
| **F** | `F8` | `DIRECCION DONDE SE DEBEN RECOGER LAS PARTES` | `<Dirección de recolección>` | Texto con bordes `b1111` |
| **G** | `G8` | `CIUDAD` | `QUITO` | Texto con bordes `b1111` |
| **H** | `H8` | **`SERIAL`** | **Vacío (`H9:H16`)** | **Campo objetivo principal.** Bordes `b1111`, `xf76` |
| **I** | `I8` | `TIPO DE PRODUCTO` | **Vacío (`I9:I16`)** | Bordes `b1111`, `xf76` |
| **J** | `J8` | `PN` | **Vacío (`J9:J16`)** | Part Number (ej. códigos Lexmark como `78C4UK0`). Bordes `b1111` |
| **K** | `K8` | `CANT` | **Vacío (`K9:K16`)** | Cantidad numérica. Bordes `b1111`, `xf78` |

- **Filas pre-formateadas disponibles actualmente:** **8 filas (Filas 9 a 16)** con idéntico patrón de estilos XF en todas las filas (`xf89, xf77, xf76, xf94, xf79, xf77, xf76, xf76, xf76, xf78`), bordes completos en las 10 columnas (`B:K`) y columnas `B:G` pre-llenadas.
- **Fila de totales (Fila 17):**
  - `K17` contiene una **fórmula BIFF8**: `=SUM(K9:K16)` (valor actual evaluado: `0`, estilo `xf90` con fondo `bg13`).
- **Validaciones de datos (`DV`):** `0` (no existen listas desplegables nativas en la hoja `SP`).

#### Hoja 2: `Hoja1` (Resumen / Tabla Dinámica)
- Contiene una tabla dinámica (`Suma de CANT` agrupada por `PN`) alimentada desde caché `_SX_DB_CUR`:
  - `A3`: `"Suma de CANT"`, `A4`: `"PN"`, `B4`: `"Total"`
  - `A5:B7`: `78C4UK0` (2), `50F4U00` (1), `56F4U00` (4) *(números de parte compatibles con suministros Lexmark)*
  - `A8:B8`: `"Total general"` (7)

---

## 4. Hallazgos Críticos y Riesgos Técnicos para Arquitectura

1. **Riesgo de pérdida de formato en `.xls` (BIFF8):**
   - El archivo es un `.xls` binario con **imagen/logo incrustado (`MSODRAWING`)**, **fórmula `=SUM(K9:K16)`** y **Tabla Dinámica en `Hoja1`**.
   - Las librerías Python tradicionales para `.xls` (`xlwt` + `xlutils.copy`) **no preservan** imágenes incrustadas ni tablas dinámicas al guardar.
   - Para garantizar preservación fiel del formato original `.xls`, la arquitectura deberá considerar:
     - **Opción A (Nativa Windows):** Manipulación mediante **Microsoft Excel COM** (`pywin32` / `xlwings`) sobre una copia de respaldo automática, preservando el 100% del archivo `.xls`, estilos, logo, fórmula de suma y tabla dinámica.
     - **Opción B (Migración a `.xlsx`):** Convertir la plantilla a `.xlsx` (una sola vez) y operar con `openpyxl`, si el flujo operativo permite entregar `.xlsx` en lugar de `.xls`.
2. **Desplazamiento obligatorio de la fila de totales (`K17`):**
   - Al exceder las 8 filas iniciales (`9..16`), **no se debe sobrescribir la fila 17**, pues contiene `=SUM(K9:K16)`.
   - Se debe **insertar una nueva fila antes de la fila de totales**, duplicar el formato completo (`B:K`), copiar los datos fijos del sitio (`B:G`) de la fila anterior y actualizar la fórmula de `K{N}` a `=SUM(K9:K{N-1})`.
3. **Detección de serie desde fotografías reales de suministros:**
   - Las etiquetas de tóner, unidad de imagen y fusor suelen contener códigos de barras (Code 128, DataMatrix, QR), múltiples códigos impresos (Part Number `PN`, Número de Serie `S/N`, lote, modelo) y condiciones variables de luz/enfoque.
   - Combinar **lectura de códigos de barras** + **OCR local (Tesseract 5.5 ya instalado)** o **modelo de visión IA** con **confirmación/edición humana previa al guardado** reducirá drásticamente errores de escritura en el Excel.
