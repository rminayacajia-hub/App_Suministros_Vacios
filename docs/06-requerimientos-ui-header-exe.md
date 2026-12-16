# 06 — Requerimientos: Cabecera Ejecutiva (Opción A), Favicon y Compatibilidad `.exe` (PyInstaller `--onedir`)

**Proyecto:** `App_Suministros_Vacios` — Identificación de Seriales de Suministros Vacíos y Registro en Excel  
**Modo de proyecto:** *Brownfield* (Sistema Existente en evolución)  
**Rama Git verificada:** `feat/ajustes-ui-creacion-exe`  
**Responsable:** Subagente `@analista`  
**Documentos base relacionados:** [`docs/01-requerimientos-e-historias.md`](01-requerimientos-e-historias.md) · [`docs/02-arquitectura-y-flujos.md`](02-arquitectura-y-flujos.md) · [`docs/04-requerimientos-lector-barras.md`](04-requerimientos-lector-barras.md) · [`docs/05-plan-lector-barras.md`](05-plan-lector-barras.md)

---

## 1. Contexto *Brownfield* y Diagnóstico Verificado

### 1.1 Hallazgos Literales en el Código Actual

La inspección en solo lectura del código en la rama `feat/ajustes-ui-creacion-exe` confirmó los siguientes puntos exactos a resolver:

| Componente | Archivo y Líneas Verificadas | Estado Actual Detectado | Impacto / Brecha |
| :--- | :--- | :--- | :--- |
| **Versión del paquete** | `pyproject.toml` (L6-L7) vs. `src/suministros_app/__init__.py` (L4) | `pyproject.toml` declara `name = "suministros-app"` y `version = "0.2.0"`, pero `__init__.py` mantiene `__version__ = "0.1.0"` fijo (*hardcoded*). | La cabecera y `/api/v1/health` muestran `v0.1.0` en lugar de la versión real del paquete (`0.2.0`). |
| **Cabecera web (`topbar`)** | `src/suministros_app/presentation/templates/index.html` (L10-L24) y `static/styles.css` (L60-L119) | Muestra un cuadro gris con texto plano `SV` (`.brand-icon`), subtítulo orientado solo a fotos (*"Lectura local individual o por lotes (50+ fotos) y actualización fiel en Excel HVQ"*) y a la derecha únicamente la píldora `Modo Local 100% Offline` y texto plano `v0.1.0`. | No refleja el modo pistola lector de barras, carece de identidad visual ejecutiva moderna, fecha operativa visible e indicador de estado vivo. |
| **Favicon (`404`)** | `index.html` (L3-L8), `src/suministros_app/presentation/routes.py` y `static/` | No existe ningún archivo de favicon en `static/`, no hay `<link rel="icon">` en `index.html` ni endpoint `GET /favicon.ico` en `routes.py`. | Cada carga de la app genera `GET /favicon.ico 404 Not Found` en consola del navegador y en los logs de Uvicorn. |
| **Rutas de recursos internos** | `presentation/main.py` (L38), `presentation/routes.py` (L43), `infrastructure/excel/generador_plantilla.py` (L53) | Resuelven `static/`, `templates/` y `assets/logo_hvq.png` (confirmado existente) exclusivamente mediante `Path(__file__).resolve().parent / ...`. | En un ejecutable congelado con PyInstaller (`--onedir`), los datos empaquetados pueden residir bajo `sys._MEIPASS` (`_internal/`), provocando fallos de `FileNotFoundError` o ausencia de estáticos/logo si no existe resolución centralizada compatible con `sys.frozen`. |
| **Rutas operativas externas** | `src/suministros_app/config.py` (L16 y L84-L89) | `env_file=".env"` y `ruta_excel_dir` (`(Path.cwd() / ruta).resolve()`) dependen del directorio de trabajo actual (`Path.cwd()`). | Si el usuario lanza el `.exe` desde un acceso directo o desde otra carpeta, `.env` y `Suministros_Vacios/` no se resolverán junto al ejecutable (`Path(sys.executable).resolve().parent`). |
| **Arranque y navegador** | `run_app.py` (L11-L27) | Inicia `uvicorn.run("suministros_app.presentation.main:app", ...)` sin abrir el navegador automáticamente y usando importación por cadena (sensible al congelamiento de PyInstaller). | El usuario final debe abrir manualmente `http://127.0.0.1:8000` tras ejecutar el `.exe`. |

### 1.2 Alcance Aprobado y Restricción Explícita

El alcance aprobado para esta iteración abarca exclusivamente tres bloques:
1. **Cabecera Opción A — Oscuro Ejecutivo Moderno** (identidad SVG, degradado azul noche/índigo, *glassmorphism*, subtítulo actualizado, versión real dinámica, píldora verde pulsante y fecha actual).
2. **Corrección definitiva de `GET /favicon.ico 404 Not Found`** (`static/favicon.svg`, enlace en `index.html` y ruta `GET /favicon.ico` en `routes.py`).
3. **Compatibilidad para empaquetado `.exe` con PyInstaller (`--onedir`) + apertura automática del navegador** (resolución dual de rutas internas/externas y apertura condicionada de `http://127.0.0.1:8000` controlada por variable de entorno).

> **RESTRICCIÓN EXPLÍCITA (INVIOLABLE):** **NO modificar** la caja ni el comportamiento del **Modo Pistola Lectora** (`<section id="panel-lector-hid" ...>`, líneas 238-398 de `index.html`, ni sus estilos/lógica en `lector_hid.js` / `styles.css`).

---

## 2. Requerimientos Funcionales (RF-21 a RF-28)

*(Continúa la numeración oficial desde `RF-20` de [`docs/04-requerimientos-lector-barras.md`](04-requerimientos-lector-barras.md)).*

### Bloque A — Cabecera Opción A (Oscuro Ejecutivo Moderno) y Versión Real

| ID | Requerimiento | Prioridad |
| :--- | :--- | :---: |
| **RF-21** | **Ícono SVG moderno en la cabecera:** Reemplazar el cuadro gris con letras `SV` (`.brand-icon`) por un **ícono SVG vectorial** limpio que combine la metáfora de **código de barras + documento/hoja**, alojado dentro de un badge cuadrado/redondeado con degradado sutil y brillo tenue. | Alta |
| **RF-22** | **Estilo visual Oscuro Ejecutivo Moderno (Opción A):** Actualizar `.topbar` con un fondo degradado azul noche/índigo moderno, un acento luminoso superior/radial sutil y chips/badges con estilo *glassmorphism* limpio (transparencia, borde traslúcido y contraste legible), preservando el diseño responsivo en escritorio y pantallas medianas. | Alta |
| **RF-23** | **Subtítulo unificado de captura:** Actualizar el subtítulo de la cabecera al texto exacto: *"Escaneo con pistola de código de barras o fotografías y registro automático en Excel"*. | Alta |
| **RF-24** | **Versión dinámica real del paquete:** Corregir el valor fijo `0.1.0` en `src/suministros_app/__init__.py` para resolver dinámicamente la versión instalada del paquete `suministros-app` (p. ej. vía `importlib.metadata.version("suministros-app")`, sincronizada con `pyproject.toml`, con fallback seguro si los metadatos no están disponibles en un entorno congelado o sin instalar) y reflejarla consistentemente en la cabecera (`v{{ version }}`), en FastAPI (`app.version`) y en `GET /api/v1/health`. | Alta |
| **RF-25** | **Indicadores útiles a la derecha de la cabecera:** Mostrar en `.topbar-meta` tres elementos con estilo *glassmorphism* limpio: (a) **píldora de estado con punto verde pulsante** con texto `Local · 100% Offline` (conservando `data-testid="badge-modo"`), (b) **chip de fecha actual** formateada en español de forma clara y legible (ej. `DD/MM/YYYY` o `DD mmm YYYY`), y (c) **chip de versión real** (`v{{ version }}`). | Alta |

### Bloque B — Favicon y Eliminación de `404 Not Found`

| ID | Requerimiento | Prioridad |
| :--- | :--- | :---: |
| **RF-26** | **Favicon SVG y soporte `GET /favicon.ico`:** Crear un favicon SVG limpio y coherente con el nuevo ícono de la cabecera en `src/suministros_app/presentation/static/favicon.svg`, enlazarlo en `<head>` de `index.html` (`<link rel="icon" type="image/svg+xml" href="/static/favicon.svg" />`) y registrar una ruta explícita `GET /favicon.ico` en `routes.py` (`include_in_schema=False`) que responda con éxito (`HTTP 200`, sirviendo el recurso con `Content-Type` adecuado o redirección/respuesta válida sin error) para eliminar definitivamente los `404 Not Found` en navegador y logs de Uvicorn. | Alta |

### Bloque C — Compatibilidad PyInstaller (`--onedir`) y Apertura Automática del Navegador

| ID | Requerimiento | Prioridad |
| :--- | :--- | :---: |
| **RF-27** | **Resolución segura de rutas duales (Desarrollo vs. PyInstaller `--onedir`):** Implementar un resolvedor centralizado de rutas que distinga automáticamente entre ejecución normal en desarrollo y ejecución congelada (`getattr(sys, "frozen", False)` y `sys._MEIPASS`): (a) los **recursos empaquetados** (`presentation/templates/`, `presentation/static/`, `infrastructure/excel/assets/logo_hvq.png`) deben resolverse correctamente desde `sys._MEIPASS` cuando la app está congelada y desde el árbol del paquete en desarrollo; (b) las **rutas operativas externas** (archivo `.env` y carpeta `Suministros_Vacios/` cuando `EXCEL_DIR` es relativa) deben resolverse **junto al directorio del ejecutable** (`Path(sys.executable).resolve().parent`) en modo congelado y desde la raíz/CWD en desarrollo, respetando siempre rutas absolutas explícitas en `EXCEL_DIR`. | Alta |
| **RF-28** | **Apertura automática del navegador al iniciar `run_app.py`:** Al arrancar el servidor desde `run_app.py`, abrir automáticamente la URL local de la aplicación (`http://127.0.0.1:8000` o `http://{app_host}:{app_port}` según configuración) en el navegador predeterminado del usuario una vez iniciado/disponible el servidor. Esta conducta debe ser configurable y desactivable mediante variable de entorno (ej. `APP_ABRIR_NAVEGADOR=true` por defecto; `false` para pruebas automatizadas, CI o ejecución *headless*). | Alta |

---

## 3. Requerimientos No Funcionales (RNF-13 a RNF-18)

*(Continúa la numeración oficial desde `RNF-12` de [`docs/04-requerimientos-lector-barras.md`](04-requerimientos-lector-barras.md)).*

| ID | Categoría | Especificación Verificable |
| :--- | :--- | :--- |
| **RNF-13** | **Cero regresiones y frontera estricta de UI** | Ningún elemento, clase, ID o `data-testid` dentro de `<section id="panel-lector-hid">` (Modo Pistola Lectora) puede ser alterado. Los atributos `data-testid` existentes en la cabecera (como `badge-modo`) y en el resto de la aplicación deben preservarse para no romper la suite de pruebas ni los selectores E2E. |
| **RNF-14** | **Accesibilidad y contraste visual (WCAG AA)** | Todos los textos, chips *glassmorphism*, fecha y versión sobre el degradado azul noche/índigo de la cabecera deben mantener una relación de contraste mínima de `4.5:1`. El ícono SVG decorativo y el punto verde pulsante deben llevar `aria-hidden="true"`, y la animación de pulso debe respetar `@media (prefers-reduced-motion: reduce)`. |
| **RNF-15** | **Operación 100% Offline** | Tanto el ícono SVG de la cabecera como `static/favicon.svg` deben ser recursos vectoriales locales embebidos/estáticos sin fuentes externas ni llamadas a CDN. |
| **RNF-16** | **Seguridad de rutas y arranque local (OWASP)** | La resolución de rutas para PyInstaller debe normalizar rutas con `Path.resolve()` y mantener intacta la protección contra *Path Traversal* (`validar_ruta_excel`). La apertura del navegador debe usar únicamente la librería estándar segura (`webbrowser.open(...)`) con URL construida a partir del `app_host` (local) y `app_port` validados por Pydantic, sin invocar subprocesos de shell (`shell=True`). |
| **RNF-17** | **Compatibilidad real con PyInstaller `--onedir`** | `run_app.py` debe permitir el arranque de Uvicorn en binario congelado sin fallos de importación dinámica de módulos ni bloqueo del hilo principal al abrir el navegador; la consulta de versión (`__version__`) nunca debe lanzar `PackageNotFoundError` sin capturar al ejecutarse dentro del `.exe`. |
| **RNF-18** | **Testabilidad y no interferencia en CI/CD** | Las funciones de resolución de rutas (modo desarrollo vs. `sys.frozen` simulado con `monkeypatch`), la lectura de versión real, la respuesta `200` de `GET /favicon.ico` y el control de `APP_ABRIR_NAVEGADOR` deben poder validarse en pruebas unitarias/integración con `pytest` sin abrir ventanas reales de navegador. |

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-07 — Identidad visual moderna y metadatos claros en la cabecera
**Como** operador de logística HVQ,  
**quiero** ver una cabecera moderna con un ícono claro de escaneo/documento, el subtítulo que refleje tanto pistola como fotografías, la fecha del día, el indicador de operación local y la versión real del sistema,  
**para** identificar de un vistazo el estado operativo y la versión de la aplicación sin confusiones.

**Criterios de Aceptación:**
- **Dado** que el usuario abre `http://127.0.0.1:8000/`,  
  **cuando** se renderiza `<header class="topbar">`,  
  **entonces** se muestra un ícono SVG de código de barras + documento (no el texto `SV`), el degradado azul noche/índigo con chips *glassmorphism* y el subtítulo exacto *"Escaneo con pistola de código de barras o fotografías y registro automático en Excel"*.
- **Dado** que `pyproject.toml` define la versión `0.2.0` del paquete `suministros-app`,  
  **cuando** se consulta `/` y `/api/v1/health`,  
  **entonces** ambos muestran la versión real (`v0.2.0` / `"0.2.0"`) y no `0.1.0`.
- **Dado** que la cabecera se renderiza en la parte derecha (`.topbar-meta`),  
  **cuando** el usuario observa los indicadores,  
  **entonces** visualiza la píldora con punto verde pulsante (`Local · 100% Offline`), la fecha actual del sistema y el chip con la versión real.
- **Dado** que el usuario cambia a la pestaña *Modo Pistola Lectora*,  
  **cuando** inspecciona `#panel-lector-hid`,  
  **entonces** su estructura, diseño y comportamiento permanecen 100% intactos respecto a la versión previa.

### HU-08 — Eliminación de errores `404` de favicon en navegador y logs
**Como** operador y administrador técnico,  
**quiero** que la aplicación cuente con un favicon SVG propio y responda correctamente a `/favicon.ico`,  
**para** identificar la pestaña en el navegador y mantener los logs del servidor libres de falsos errores `404 Not Found`.

**Criterios de Aceptación:**
- **Dado** que el navegador carga `/`,  
  **cuando** procesa `<head>` y solicita `/static/favicon.svg` o `/favicon.ico`,  
  **entonces** ambas peticiones retornan código HTTP `200 OK` sin ningún `404 Not Found` en consola JS ni en logs de Uvicorn.

### HU-09 — Ejecución portable desde `.exe` empaquetado con PyInstaller (`--onedir`)
**Como** usuario final en Windows sin conocimientos de Python,  
**quiero** ejecutar la aplicación compilada con PyInstaller (`--onedir`) desde cualquier acceso directo o carpeta,  
**para** que cargue la interfaz web, estilos, favicon y logo Excel correctamente, y lea/escriba `.env` y `Suministros_Vacios/` junto al ejecutable.

**Criterios de Aceptación:**
- **Dado** un entorno congelado (`sys.frozen = True`, `sys._MEIPASS` apuntando al directorio de recursos empaquetados y `sys.executable` apuntando al `.exe`),  
  **cuando** la aplicación resuelve `templates/`, `static/` y `assets/logo_hvq.png`,  
  **entonces** los ubica dentro de `sys._MEIPASS` sin errores de ruta.
- **Dado** el mismo entorno congelado iniciado desde un directorio de trabajo distinto (`cwd` diferente a la carpeta del `.exe`),  
  **cuando** `Settings` carga `.env` y resuelve `ruta_excel_dir` (con valor relativo `Suministros_Vacios`),  
  **entonces** ambos se resuelven respecto al directorio padre de `sys.executable`.
- **Dado** un entorno de desarrollo normal (`sys.frozen` ausente o `False`),  
  **cuando** se ejecuta la app o `pytest`,  
  **entonces** los recursos internos y rutas operativas continúan funcionando exactamente igual que antes.

### HU-10 — Apertura automática del navegador al iniciar la aplicación
**Como** usuario final que hace doble clic en `run_app.py` o en el `.exe`,  
**quiero** que mi navegador predeterminado se abra automáticamente en `http://127.0.0.1:8000`,  
**para** empezar a escanear suministros de inmediato sin escribir direcciones manualmente.

**Criterios de Aceptación:**
- **Dado** que `APP_ABRIR_NAVEGADOR` está habilitado (valor por defecto `true`),  
  **cuando** se ejecuta `run_app.py`,  
  **entonces** el servidor Uvicorn inicia normalmente y el navegador predeterminado se abre automáticamente en `http://{app_host}:{app_port}` sin bloquear el servidor.
- **Dado** que `APP_ABRIR_NAVEGADOR=false` en entorno o `.env`,  
  **cuando** se ejecuta `run_app.py` o la suite de pruebas,  
  **entonces** no se invoca la apertura del navegador.

---

## 5. Flujo de Resolución de Rutas y Arranque (Diagrama Mermaid)

```mermaid
flowchart TD
    Inicio["Inicio: run_app.py o App_Suministros_Vacios.exe"] --> CheckFrozen{"¿sys.frozen activo?"}

    CheckFrozen -- "Sí (PyInstaller --onedir)" --> BaseInterna["Base recursos empaquetados: sys._MEIPASS"]
    CheckFrozen -- "Sí (PyInstaller --onedir)" --> BaseExterna["Base operativa externa: dir(sys.executable)"]

    CheckFrozen -- "No (Desarrollo / pytest)" --> BaseDevInt["Base recursos: árbol src/suministros_app/"]
    CheckFrozen -- "No (Desarrollo / pytest)" --> BaseDevExt["Base operativa: CWD / raíz proyecto"]

    BaseInterna --> Rec["templates/ · static/ (styles, js, favicon.svg) · assets/logo_hvq.png"]
    BaseDevInt --> Rec

    BaseExterna --> Ext[".env · Suministros_Vacios/ (si EXCEL_DIR es relativa)"]
    BaseDevExt --> Ext

    Rec --> FastAPI["FastAPI crear_app() + versión real (__version__)"]
    Ext --> Settings["Settings (pydantic-settings)"]
    Settings --> FastAPI

    FastAPI --> Uvicorn["Arranque Uvicorn en http://app_host:app_port"]
    Settings --> CheckNav{"¿APP_ABRIR_NAVEGADOR = true?"}

    CheckNav -- "Sí" --> AbrirNav["Hilo/temporizador no bloqueante: webbrowser.open(URL)"]
    CheckNav -- "No (CI / pruebas / headless)" --> SoloServer["Solo servidor HTTP activo"]

    AbrirNav --> UI["GET / (Cabecera Opción A + fecha + v0.2.0) y GET /favicon.ico (200 OK)"]
    Uvicorn --> UI
```

---

## 6. Matriz de Impacto Esperado (Solo Diagnóstico)

| Archivo | Tipo de Cambio Previsto | Detalle del Impacto |
| :--- | :--- | :--- |
| `src/suministros_app/__init__.py` | Modificar | Resolución dinámica de `__version__` desde metadatos del paquete `suministros-app` con fallback seguro. |
| Módulo utilitario de rutas (a definir por `@orquestador`) | Nuevo | Centralizar `obtener_directorio_recursos()` y `obtener_directorio_base_app()` para modo desarrollo vs. PyInstaller (`sys.frozen` / `sys._MEIPASS`). |
| `src/suministros_app/config.py` | Modificar | Resolver `.env` y `ruta_excel_dir` junto al ejecutable en modo congelado; agregar campo `app_abrir_navegador: bool = True`. |
| `src/suministros_app/presentation/main.py` | Modificar | Resolver `DIRECTORIO_STATIC` mediante utilidad compatible con PyInstaller. |
| `src/suministros_app/presentation/routes.py` | Modificar | Resolver `DIRECTORIO_TEMPLATES` compatible con PyInstaller, inyectar fecha actual a `index.html` y añadir `GET /favicon.ico`. |
| `src/suministros_app/infrastructure/excel/generador_plantilla.py` | Modificar | Resolver `RUTA_LOGO_INTERNO` (`assets/logo_hvq.png`) compatible con PyInstaller. |
| `src/suministros_app/presentation/static/favicon.svg` | Nuevo | Ícono vectorial SVG limpio (código de barras + documento). |
| `src/suministros_app/presentation/templates/index.html` | Modificar (solo `<head>` y `<header class="topbar">`) | `<link rel="icon">`, ícono SVG, nuevo subtítulo, píldora pulsante, fecha y versión. **Intocable:** `#panel-lector-hid`. |
| `src/suministros_app/presentation/static/styles.css` | Modificar (solo sección `/* Topbar */`) | Estilos Opción A (degradado azul noche/índigo, *glassmorphism*, animación de punto verde pulsante con soporte `prefers-reduced-motion`). **Intocable:** estilos de `#panel-lector-hid`. |
| `run_app.py` | Modificar | Soporte de arranque compatible con PyInstaller y apertura automática del navegador controlada por `settings.app_abrir_navegador`. |
