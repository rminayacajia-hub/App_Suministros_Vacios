# 07 — Plan de Arquitectura e Implementación: Cabecera Ejecutiva (Opción A), Favicon y Compatibilidad `.exe` (PyInstaller `--onedir`)

**Proyecto:** `App_Suministros_Vacios`  
**Modo:** *Brownfield* (evolución sin ruptura sobre `v0.2.0` / Baseline `148/148` pruebas en verde)  
**Rama Git activa:** `feat/ajustes-ui-creacion-exe`  
**Responsable:** Subagente `@orquestador`  
**Documentos base:** [`docs/06-requerimientos-ui-header-exe.md`](06-requerimientos-ui-header-exe.md) · [`docs/05-plan-lector-barras.md`](05-plan-lector-barras.md) · [`docs/03-arquitectura-propuesta.md`](03-arquitectura-propuesta.md)

> **RESTRICCIÓN INVIOLABLE DE ALCANCE:** Queda **estrictamente prohibido** modificar `<section id="panel-lector-hid">` en `index.html`, sus estilos en `styles.css` o la lógica de `lector_hid.js`.

---

## 1. Fuentes Técnicas Oficiales Validadas

Todas las decisiones de diseño de este plan se respaldan en documentación oficial vigente:

| Área Técnica | Estándar / Documentación Oficial | Versión / Referencia | URL Oficial |
| :--- | :--- | :--- | :--- |
| **Empaquetado y rutas en tiempo de ejecución** | PyInstaller Documentation — *Run-time Information* (`sys.frozen`, `sys._MEIPASS`, `sys.executable`) y *Adding Data Files* (`--onedir`, `--add-data`) | PyInstaller 6.x (`_internal/` en `--onedir`) | https://pyinstaller.org/en/stable/runtime-information.html y https://pyinstaller.org/en/stable/spec-files.html#adding-data-files |
| **Versión dinámica del paquete** | Python 3.11 Standard Library — `importlib.metadata.version` y `PackageNotFoundError` | Python `>=3.11` (`pyproject.toml`) | https://docs.python.org/3.11/library/importlib.metadata.html |
| **Favicon SVG + fallback `.ico`** | MDN Web Docs — `<link rel="icon" type="image/svg+xml">` y compatibilidad `favicon.ico` (`sizes="any"`) | HTML Living Standard / MDN | https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes/rel#icon |
| **Accesibilidad de animaciones y contraste** | MDN Web Docs — `@media (prefers-reduced-motion: reduce)` y WCAG 2.1 AA (contraste mínimo `4.5:1`) | WCAG 2.1 AA | https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion |
| **Seguridad en arranque y rutas** | OWASP Path Traversal & OS Command Injection Prevention (`Path.resolve()`, validación de prefijo y `webbrowser.open` sin `shell=True`) | OWASP Cheat Sheet Series | https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html |

---

## 2. Diseño Modular SOLID (Sin Ruptura)

### 2.1 Nuevo Módulo Puro de Infraestructura/Runtime: `src/suministros_app/runtime_paths.py`

**Principio SRP:** Única fuente de verdad para distinguir entre ejecución en desarrollo (`python run_app.py` / `pytest`) y ejecución congelada con PyInstaller (`--onedir`), separando **recursos internos empaquetados** de **rutas operativas externas persistentes**.

| Función Pública | Responsabilidad | Modo Desarrollo (`sys.frozen` ausente/`False`) | Modo PyInstaller (`sys.frozen=True` y `sys._MEIPASS`) |
| :--- | :--- | :--- | :--- |
| `es_ejecutable_congelado() -> bool` | Detecta si el proceso corre dentro de un bundle PyInstaller. | `False` | `True` (`bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))`) |
| `obtener_directorio_recursos() -> Path` | Retorna la raíz donde viven los recursos internos del paquete (`templates/`, `static/`, `assets/`). | `Path(__file__).resolve().parent` (`src/suministros_app/`) | `(Path(sys._MEIPASS).resolve() / "suministros_app")` |
| `obtener_directorio_base_operativo() -> Path` | Retorna la carpeta externa persistente para `.env` y `Suministros_Vacios/`. | `Path.cwd().resolve()` | `Path(sys.executable).resolve().parent` (carpeta del `.exe`) |
| `resolver_recurso_interno(*partes: str) -> Path` | Resuelve una ruta interna relativa bajo `obtener_directorio_recursos()` validando que no escape del directorio base (`is_relative_to`, defensa anti-*Path Traversal*). | `src/suministros_app/<partes>` | `<_MEIPASS>/suministros_app/<partes>` |

#### Integración en los 4 consumidores actuales (sin romper firmas ni pruebas)

1. **`src/suministros_app/config.py`**:
   - Añadir campo tipado:
     ```python
     app_abrir_navegador: bool = Field(
         default=True,
         description="Indica si `run_app.py` abre automáticamente el navegador al iniciar.",
     )
     ```
   - En `Settings.__init__(self, **values: Any)`: si `"_env_file"` no fue pasado explícitamente, asignar `values["_env_file"] = obtener_directorio_base_operativo() / ".env"`. Así en desarrollo carga `CWD/.env` exactamente como antes, en `.exe` carga `.env` junto al ejecutable sin importar el directorio de trabajo, y en tests respeta cualquier `_env_file` explícito.
   - En `Settings.ruta_excel_dir`: si `Path(self.excel_dir).is_absolute()` devuelve `ruta.resolve()`; si es relativa devuelve `(obtener_directorio_base_operativo() / ruta).resolve()`.
   - Documentar `APP_ABRIR_NAVEGADOR=true` en `.env.example`.

2. **`src/suministros_app/presentation/main.py`**:
   - Sustituir `Path(__file__).resolve().parent / "static"` por `resolver_recurso_interno("presentation", "static")` (manteniendo `DIRECTORIO_STATIC` y resolviendo en `crear_app()` para compatibilidad con `monkeypatch`).

3. **`src/suministros_app/presentation/routes.py`**:
   - Sustituir `Path(__file__).resolve().parent / "templates"` por `resolver_recurso_interno("presentation", "templates")`.
   - Utilizar `resolver_recurso_interno("presentation", "static", "favicon.svg")` en el nuevo endpoint `GET /favicon.ico`.

4. **`src/suministros_app/infrastructure/excel/generador_plantilla.py`**:
   - Sustituir `Path(__file__).resolve().parent / "assets" / "logo_hvq.png"` por `resolver_recurso_interno("infrastructure", "excel", "assets", "logo_hvq.png")`.

---

### 2.2 Versión Dinámica del Paquete: `src/suministros_app/__init__.py`

- Reemplazar `__version__ = "0.1.0"` por resolución dinámica oficial con `importlib.metadata.version("suministros-app")` y captura explícita de `PackageNotFoundError` retornando `VERSION_RESPALDO = "0.2.0"` (sincronizada con `pyproject.toml`).
- Exponer `obtener_version_paquete() -> str` para facilitar pruebas unitarias con `monkeypatch`.
- **Efecto automático sin duplicación:** `FastAPI(..., version=__version__)`, `GET /api/v1/health` y la cabecera `v{{ version }}` mostrarán `0.2.0` de forma coherente y nunca lanzarán `PackageNotFoundError` en binario congelado (`RNF-17`).

---

### 2.3 Arranque Compatible con PyInstaller y Apertura Automática del Navegador: `run_app.py`

- **Compatibilidad PyInstaller:** Importar `app` directamente (`from suministros_app.presentation.main import app`) y llamar `uvicorn.run(app, host=settings.app_host, port=settings.app_port, reload=False)` en lugar de la cadena `"suministros_app.presentation.main:app"`.
- **Protección `sys.path`:** Solo insertar `src/` en `sys.path` cuando `not es_ejecutable_congelado()` y `RUTA_SRC.is_dir()`.
- **Apertura de navegador segura y no bloqueante (`RF-28`, `RNF-16`, `RNF-18`):**
  - Soportar flag CLI opcional `--no-browser` vía `argparse` (sin afectar `python run_app.py`).
  - Helper puro `construir_url_local(host: str, port: int) -> str`: normaliza `0.0.0.0` a `127.0.0.1` y construye `http://{host_navegador}:{port}` sin aceptar esquemas externos.
  - Helper `programar_apertura_navegador(url: str, retraso_segundos: float = 1.2) -> threading.Timer`: lanza un `threading.Timer` daemon que invoca `webbrowser.open(url)` (librería estándar, cero `subprocess` ni `shell=True`).
  - Solo se dispara cuando `settings.app_abrir_navegador and not args.no_browser`.
  - En bloque `try ... finally` de `main()`, cancelar el timer (`timer.cancel()`) si el servidor se detiene antes del disparo.

---

### 2.4 Favicon SVG y Eliminación Definitiva de `404 Not Found` (`RF-26`)

1. **Nuevo archivo `src/suministros_app/presentation/static/favicon.svg`:**
   - SVG vectorial limpio y 100% offline (`viewBox="0 0 32 32"`), sin scripts ni referencias externas, representando una hoja/documento con líneas de código de barras sobre fondo degradado azul noche/índigo coherente con la cabecera.
2. **Enlace en `src/suministros_app/presentation/templates/index.html` (`<head>`):**
   ```html
   <link rel="icon" type="image/svg+xml" href="/static/favicon.svg" />
   <link rel="icon" href="/favicon.ico" sizes="any" />
   ```
3. **Endpoint explícito en `src/suministros_app/presentation/routes.py`:**
   - Registrar `@router.get("/favicon.ico", include_in_schema=False)` que devuelva `FileResponse(path=str(ruta_favicon), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})` con `HTTP 200 OK` (y fallback limpio `Response(status_code=204)` si el archivo no estuviera presente).
   - Resultado: **0 errores `404 Not Found`** en navegador y logs de Uvicorn.

---

### 2.5 Cabecera Opción A — Oscuro Ejecutivo Moderno (`RF-21` a `RF-25`, `RNF-13` a `RNF-15`)

#### Cambios en `src/suministros_app/presentation/routes.py`
- Añadir helper puro `formatear_fecha_espanol(fecha: date | None = None) -> str` usando tupla constante de meses en español (`ene`, `feb`, ..., `dic`), sin depender de `locale` del SO (ej. `16 dic 2026`).
- Inyectar `"fecha_actual_display": formatear_fecha_espanol()` en el contexto de `vista_principal`.

#### Cambios acotados en `src/suministros_app/presentation/templates/index.html` (solo `<head>` y `<header class="topbar">`)
- Reemplazar el texto `SV` en `.brand-icon` por un **ícono SVG inline** (`aria-hidden="true"`) de documento + código de barras.
- Actualizar `<p class="subtitle">` al texto exacto de `RF-23`:
  `Escaneo con pistola de código de barras o fotografías y registro automático en Excel`
- Actualizar `.topbar-meta` con 3 chips *glassmorphism*:
  1. `<span class="topbar-chip topbar-chip-status" data-testid="badge-modo"><span class="status-dot" aria-hidden="true"></span>Local · 100% Offline</span>` (preserva `data-testid="badge-modo"`).
  2. `<span class="topbar-chip topbar-chip-date" data-testid="topbar-fecha">{{ fecha_actual_display }}</span>`.
  3. `<span class="topbar-chip topbar-chip-version version-tag" data-testid="topbar-version">v{{ version }}</span>`.
- **Frontera inviolable:** No se toca ninguna línea fuera de `<head>` y `<header class="topbar">`. `#panel-lector-hid` permanece 100% intacto.

#### Cambios acotados en `src/suministros_app/presentation/static/styles.css` (solo sección `/* Topbar */`)
- `.topbar`: degradado oscuro ejecutivo azul noche/índigo (`linear-gradient(135deg, #0b1120 0%, #172554 55%, #1e1b4b 100%)`), borde inferior sutil luminoso y halo radial suave.
- `.brand-icon`: badge `46x46px` con degradado azul/índigo, borde traslúcido y sombra suave.
- `.topbar-chip`: *glassmorphism* limpio (`background: rgba(255, 255, 255, 0.08)`, `border: 1px solid rgba(255, 255, 255, 0.16)`, `backdrop-filter: blur(8px)`, texto `#f8fafc` / `#e2e8f0` con contraste >= `4.5:1` WCAG AA).
- `.status-dot`: indicador verde esmeralda (`#22c55e`) con `@keyframes pulse-status-dot` y bloqueo obligatorio bajo `@media (prefers-reduced-motion: reduce)`.

---

## 3. Referencia Operativa de Empaquetado PyInstaller (`--onedir`)

Una vez implementados los cambios de esta fase, el comando oficial de empaquetado en Windows (no se ejecuta automáticamente en esta iteración salvo orden explícita) quedará soportado de forma nativa:

```powershell
pyinstaller --noconfirm --clean --onedir --name "App_Suministros_Vacios" `
  --add-data "src\suministros_app\presentation\templates;suministros_app\presentation\templates" `
  --add-data "src\suministros_app\presentation\static;suministros_app\presentation\static" `
  --add-data "src\suministros_app\infrastructure\excel\assets;suministros_app\infrastructure\excel\assets" `
  --copy-metadata suministros-app `
  run_app.py
```

---

## 4. Plan de Implementación por Fases

| Fase | Archivos | Acción Exacta |
| :---: | :--- | :--- |
| **1** | `src/suministros_app/runtime_paths.py` (nuevo) | Crear módulo puro de resolución dual de rutas (desarrollo vs. PyInstaller `--onedir`) con guarda anti-*Path Traversal*. |
| **2** | `src/suministros_app/__init__.py`, `config.py`, `.env.example` | Versión dinámica con `importlib.metadata` + fallback `"0.2.0"`; resolución `.env` y `ruta_excel_dir` vía `runtime_paths`; añadir `app_abrir_navegador` (`APP_ABRIR_NAVEGADOR=true`). |
| **3** | `presentation/main.py`, `presentation/routes.py`, `infrastructure/excel/generador_plantilla.py` | Conectar rutas internas (`static/`, `templates/`, `logo_hvq.png`) a `runtime_paths`; agregar `GET /favicon.ico` (`200 OK`) y `fecha_actual_display` en `vista_principal`. |
| **4** | `presentation/static/favicon.svg` (nuevo), `presentation/templates/index.html`, `presentation/static/styles.css` | Crear favicon SVG; actualizar `<head>` y cabecera Opción A (ícono SVG, subtítulo exacto, punto verde pulsante con `prefers-reduced-motion`, fecha y versión real). **Sin tocar `#panel-lector-hid`.** |
| **5** | `run_app.py` | Importar `app` directamente para PyInstaller, añadir `--no-browser` y apertura diferida no bloqueante con `threading.Timer` + `webbrowser.open`. |

---

## 5. Plan de Verificación y Calidad (Compuertas Post-Implementación)

1. **`@tester` (Lint + Baseline `148/148` + Nuevas Pruebas):**
   - Ejecutar `ruff check src tests` (0 errores).
   - Confirmar **Baseline `148/148`** sin regresiones.
   - Agregar pruebas automatizadas en `tests/`:
     - `test_runtime_paths.py`: modo desarrollo vs. modo congelado (`monkeypatch` de `sys.frozen`, `sys._MEIPASS`, `sys.executable`), prevención de *Path Traversal*, carga de `.env` y `ruta_excel_dir` junto al `.exe`.
     - `test_version_y_favicon.py`: `obtener_version_paquete()` (`0.2.0` y fallback ante `PackageNotFoundError`), `GET /api/v1/health` con `"version": "0.2.0"`, `GET /favicon.ico` (`200 OK`, `image/svg+xml`), `GET /static/favicon.svg` (`200 OK`) y renderizado de cabecera Opción A (`GET /`) verificando SVG, subtítulo exacto, `badge-modo`, fecha, versión `v0.2.0` e integridad de `#panel-lector-hid`.
     - `test_run_app.py`: `construir_url_local` y `programar_apertura_navegador` con `webbrowser.open` simulado, verificando que `APP_ABRIR_NAVEGADOR=false` y `--no-browser` no disparan apertura.
2. **`@qa-frontend` (Auditoría Visual y E2E en Navegador Real):**
   - Levantar la app en puerto aislado (`APP_ABRIR_NAVEGADOR=false`) y verificar en navegador real:
     - **0 errores JS** y **0 errores `404`** en `/favicon.ico` y `/static/favicon.svg`.
     - Cabecera Opción A renderizada correctamente (ícono SVG, degradado oscuro ejecutivo, punto verde pulsante, fecha en español, chip `v0.2.0`) y contraste legible.
     - Confirmación explícita de que `#panel-lector-hid` permanece visual y funcionalmente intacto.
3. **`@seguridad` (Auditoría OWASP):**
   - Validar contención de rutas en `runtime_paths.py`, ausencia de `shell=True` o URLs externas en `run_app.py`, y ausencia de scripts embebidos en `favicon.svg`.
4. **`@revisor` (Auditoría Final):**
   - Verificar cumplimiento SOLID (SRP), evidencia literal en código y `git status` limpio de commits/pushes no autorizados.
