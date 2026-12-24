# 09 — Plan de Arquitectura e Implementación *Brownfield*: Ejecución Oculta del `.exe` (Sin Consola), Instancia Única y Auto-Apagado Limpio

**Proyecto:** `App_Suministros_Vacios` — Identificación de Seriales de Suministros Vacíos y Registro en Excel  
**Modo de proyecto:** *Brownfield* (Extensión no disruptiva sobre v`0.3.2` — Baseline actual: **`169/169`** pruebas en verde)  
**Rama Git activa:** `chore/version-dinamica-y-script-exe`  
**Responsable:** Subagente `@orquestador`  
**Requerimientos base:** [`docs/08-requerimientos-exe-oculto-apagado.md`](08-requerimientos-exe-oculto-apagado.md) (`RF-29..RF-36`, `RNF-19..RNF-25`, `HU-11..HU-14`)

---

## 1. Fuentes Técnicas Oficiales Validadas

Todas las decisiones técnicas de este plan han sido contrastadas con documentación oficial vigente antes de proponer cambios:

| Tecnología / Estándar | Fuente Oficial Validada | Decisión Arquitectónica Respaldada |
| :--- | :--- | :--- |
| **PyInstaller (`--noconsole` / `--windowed`)** | [PyInstaller Manual — Windows and macOS Specific Options](https://pyinstaller.org/en/stable/usage.html#windows-and-mac-os-x-specific-options) | En Windows, `--noconsole` (alias `--windowed`) usa el bootloader `/SUBSYSTEM:WINDOWED` (similar a `pythonw.exe`), eliminando la ventana `cmd`, pero dejando `sys.stdout = None` y `sys.stderr = None`. Requiere protección explícita de streams y logging a archivo antes de iniciar Uvicorn. |
| **Uvicorn (`Config`, `Server`, `should_exit`, `log_config=None`)** | [Uvicorn — Running Programmatically / Settings](https://www.uvicorn.org/settings/) y [Uvicorn Server Source (`uvicorn/server.py`)](https://github.com/encode/uvicorn/blob/master/uvicorn/server.py) | Reemplazar `uvicorn.run()` por `uvicorn.Server(uvicorn.Config(app, host=..., port=..., log_config=None))` permite: (1) evitar que `dictConfig` de Uvicorn invoque `.isatty()` sobre `sys.stderr=None` y (2) ejecutar un apagado limpio del bucle ASGI asignando `server.should_exit = True`. |
| **MDN Web Docs (`navigator.sendBeacon()` y `pagehide`)** | [MDN — `Navigator.sendBeacon()`](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon) y [MDN — `Window: pagehide` event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event) | `navigator.sendBeacon()` transmite cargas pequeñas de forma asíncrona y no bloqueante durante la descarga de la pestaña sin depender de `fetch`/`XHR`. `pagehide` es preferido sobre `unload` porque es compatible con `bfcache` y no ha sido deprecado por Chrome/Firefox modernos. Se complementa con respaldo deduplicado en `beforeunload`. |
| **Python Standard Library (`RotatingFileHandler` y `urllib`)** | [Python 3.11+ `logging.handlers.RotatingFileHandler`](https://docs.python.org/3/library/logging.handlers.html#rotatingfilehandler) y [`urllib.request.ProxyHandler`](https://docs.python.org/3/library/urllib.request.html#urllib.request.ProxyHandler) | Rotación acotada de logs en `<dir_operativo>/logs/app.log` (UTF-8, `2 MB × 3` archivos) y chequeo local de instancia única con `ProxyHandler({})` para evitar que un proxy corporativo intercepte `http://127.0.0.1:{port}/api/v1/health`. |
| **OWASP API Security (Control de Acceso y DoS)** | [OWASP API Security Top 10](https://owasp.org/API-Security/) | Restricción estricta de los endpoints `/api/v1/sistema/*` a direcciones *loopback* (`127.0.0.1` / `::1`, `403 Forbidden` para otros orígenes), validación estricta de `client_id`, tamaño de cuerpo acotado y tope de sesiones en memoria. |

---

## 2. Arquitectura SOLID (SRP) Sin Ruptura

El diseño introduce únicamente **dos módulos nuevos** en `src/suministros_app/infrastructure/runtime/` y cambios quirúrgicos en la capa de entrada (`run_app.py`, `presentation/`, `config.py`, `scripts/compilar_exe.ps1`), manteniendo intactos el dominio, los casos de uso Excel, la caja del **Modo Pistola Lectora (`#panel-lector-hid`)** y las **169 pruebas existentes**.

```mermaid
flowchart LR
    subgraph Exe["run_app.py (Modo --noconsole)"]
        Log["logging_archivo.py\n(RotatingFileHandler + guardia stdout/stderr)"]
        Inst["verificar_instancia_activa()\nGET 127.0.0.1:port/api/v1/health\n(ProxyHandler vacío)"]
        Srv["uvicorn.Server(Config(..., log_config=None))"]
    end

    subgraph Runtime["infrastructure/runtime/"]
        Gestor["GestorCicloVidaServidor\n- RLock + sesiones client_id\n- gracia 8s / timeout 20s\n- operacion_critica() Excel\n- on_apagar -> server.should_exit = True"]
    end

    subgraph Web["presentation/ (FastAPI + static/app.js)"]
        Api["POST /api/v1/sistema/heartbeat\nPOST /api/v1/sistema/cerrando\n(solo 127.0.0.1 / ::1)"]
        ExcelRoutes["/registrar, /registrar-lote,\n/registros/limpiar, /archivos/crear-hoy"]
        JS["app.js\n- clientId (sessionStorage)\n- heartbeat cada 5s\n- pagehide -> sendBeacon()"]
    end

    Log --> Inst
    Inst -->|"200 OK"| Nav["Abrir navegador y salir (exit 0)"]
    Inst -->|"No responde"| Srv
    JS -->|"HTTP local"| Api
    Api --> Gestor
    ExcelRoutes -->|"with gestor.operacion_critica():"| Gestor
    Gestor -->|"Sin clientes y 0 escrituras"| Srv
```

### 2.1 Nuevo módulo: `src/suministros_app/infrastructure/runtime/gestor_ciclo_vida.py` (SRP: Ciclo de vida y concurrencia)

Responsabilidad única: rastrear sesiones activas del navegador, proteger operaciones críticas de escritura Excel y disparar el callback de apagado limpio solo cuando no queden pestañas activas ni escrituras en curso.

- **Clase `GestorCicloVidaServidor`:**
  - **Sincronización segura:** `threading.RLock()` interno para acceso seguro entre hilos de FastAPI (`def` en threadpool) y el hilo monitor (`threading.Thread(daemon=True)`).
  - **Reloj inyectable:** parámetro `reloj: Callable[[], float] = time.monotonic` para pruebas deterministas en milisegundos (`RNF-25`).
  - **Estado interno acotado:**
    - `_sesiones: dict[str, float]` (`client_id -> timestamp_ultimo_heartbeat`), con tope máximo `max_sesiones: int = 64` y purga automática de sesiones vencidas (`RNF-21`).
    - `_escrituras_activas: int = 0` protegido por el mismo `RLock`.
    - `_cierre_programado_desde: float | None`: marca el inicio de la ventana de gracia cuando la última pestaña notifica cierre o expira.
    - `_apagado_disparado: bool`: garantiza idempotencia (el callback `on_apagar` se ejecuta como máximo una vez).
  - **Parámetros configurables:**
    - `habilitado: bool = False` (desactivado por defecto en tests/CI y desarrollo si no se habilita explícitamente).
    - `gracia_cierre_segundos: float = 8.0` (ventana anti-falsos apagados tras `F5` / `Ctrl+F5`).
    - `timeout_inactividad_segundos: float = 20.0` (expira pestañas cerradas abruptamente sin `sendBeacon`, p. ej. caída del navegador).
    - `gracia_arranque_segundos: float = 45.0` (margen inicial mientras Windows abre el navegador por primera vez).
    - `on_apagar: Callable[[], None] | None = None` (en `run_app.py` marca `server.should_exit = True`).
  - **Métodos públicos:**
    - `registrar_heartbeat(client_id: str) -> int`: registra/renueva la sesión, cancela cualquier apagado pendiente (`_cierre_programado_desde = None`) y devuelve el total de sesiones activas.
    - `notificar_cierre(client_id: str) -> int`: elimina `client_id` de `_sesiones`; si no quedan sesiones activas, inicia la ventana de gracia (`_cierre_programado_desde = reloj()`).
    - `operacion_critica() -> ContextManager[None]`: context manager (`@contextmanager`) que incrementa `_escrituras_activas` al entrar y lo decrementa en `finally`, asegurando que nunca se dispare `on_apagar` mientras exista una escritura en `.xls`/`.xlsx` o creación de respaldo (`RNF-20`).
    - `evaluar_estado() -> bool`: método puro/sincronizado invocado periódicamente por el monitor (cada `0.5 s`) y directamente por pruebas unitarias. Purga sesiones expiradas; si no hay sesiones activas, venció la ventana de gracia (o de arranque si nunca hubo clientes) **y** `_escrituras_activas == 0`, invoca `on_apagar()` y retorna `True`.
    - `iniciar_monitor()` / `detener_monitor()`: controla el hilo daemon limpio usando `threading.Event`.
- **Política de activación sin ruptura en `pytest` / CI (`RF-35`):**
  - En `crear_app()`, el gestor se instancia con `habilitado=False` por defecto, de modo que los tests existentes con `TestClient` jamás disparan hilos ni cierres.
  - En `run_app.py`, una función pura `debe_activar_auto_apagado(settings, es_congelado, cli_sin_auto_apagado, environ)` decide:
    1. Si `PYTEST_CURRENT_TEST` está presente, `CI=true` o se pasó `--sin-auto-apagado` -> **`False`**.
    2. Si `settings.app_auto_apagado` está definido explícitamente (`true`/`false` en `.env`) -> usa ese valor.
    3. Si es `None` (por defecto) -> **`True` solo en modo `.exe` congelado (`sys.frozen`)** y `False` en desarrollo por consola (`python run_app.py`).

### 2.2 Nuevo módulo: `src/suministros_app/infrastructure/runtime/logging_archivo.py` (SRP: Logging seguro sin consola)

Responsabilidad única: inicializar logging rotativo en disco y blindar `sys.stdout`/`sys.stderr` cuando el ejecutable corre bajo PyInstaller `--noconsole`.

- **Función `asegurar_streams_estandar() -> None`:**
  - Si `sys.stdout is None` o `sys.stderr is None`, redirige el stream nulo a un escritor seguro (`_NullWriter` con `write`, `flush`, `isatty() -> False`) para evitar `AttributeError` en cualquier librería de terceros (Uvicorn, Click, etc.).
- **Función `configurar_logging_operativo(directorio_base: Path | None = None, nivel: int = logging.INFO) -> Path`:**
  - Crea `<obtener_directorio_base_operativo()>/logs/` si no existe (`exist_ok=True`).
  - Adjunta `RotatingFileHandler(ruta_log, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8")` al logger raíz y a los loggers `uvicorn`, `uvicorn.error`, `uvicorn.access` (evitando duplicar handlers si se llama más de una vez).
  - Si `sys.stderr` es una consola real interactiva (modo desarrollo), conserva un `StreamHandler` de consola; si corre sin consola (`--noconsole`), escribe únicamente a `logs/app.log`.
  - Nunca registra secretos ni variables de `.env` (`RNF-22`).

### 2.3 Actualización de `src/suministros_app/config.py` y `.env.example`

Agregar campos tipados en `Settings` con valores por defecto seguros:
- `app_auto_apagado: bool | None = Field(default=None, ...)`
- `app_apagado_gracia_segundos: float = Field(default=8.0, ge=2.0, le=120.0, ...)`
- `app_heartbeat_timeout_segundos: float = Field(default=20.0, ge=5.0, le=300.0, ...)`
- `app_arranque_gracia_segundos: float = Field(default=45.0, ge=10.0, le=300.0, ...)`

Documentar estas variables comentadas en `.env.example` con su explicación clara en español.

### 2.4 Actualización de `run_app.py` (Instancia única y Uvicorn controlable)

- **Detección de instancia única (`RF-36`):**
  - Nueva función `instancia_activa_en_url(url_base: str, timeout_segundos: float = 1.0) -> bool`: consulta `GET {url_base}/api/v1/health` usando `urllib.request.build_opener(urllib.request.ProxyHandler({}))` para ignorar proxies corporativos de Windows. Si responde HTTP `200`, devuelve `True`.
  - En `main()`: antes de levantar Uvicorn, si `instancia_activa_en_url(url_local)` es `True`:
    - Si `settings.app_abrir_navegador and not args.no_browser`, llama a `webbrowser.open(url_local)`.
    - Registra en `logs/app.log` que se reutilizó la instancia activa y retorna limpiamente (`return`, código de salida `0`).
- **Arranque con `uvicorn.Server` y `log_config=None` (`RF-30`, `RF-34`):**
  - Llama primero a `asegurar_streams_estandar()` y `configurar_logging_operativo()`.
  - Configura `config = uvicorn.Config(app, host=settings.app_host, port=settings.app_port, log_config=None, access_log=False)` y `server = uvicorn.Server(config)`.
  - Conecta `gestor = app.state.gestor_ciclo_vida` con `on_apagar=lambda: setattr(server, "should_exit", True)`, activa su monitor si `debe_activar_auto_apagado(...)` es `True`, y ejecuta `server.run()`.
  - En `finally`: cancela el timer de navegador y llama `gestor.detener_monitor()`.
- **Nuevo flag CLI:** `--sin-auto-apagado` (útil para diagnóstico manual).

### 2.5 Actualización de `presentation/main.py`, `routes.py` y `schemas.py`

- **`presentation/main.py`:** instancia `GestorCicloVidaServidor` (desactivado por defecto) en `app.state.gestor_ciclo_vida`.
- **`presentation/schemas.py`:** agrega `SolicitudSistemaClienteRequest` (con `client_id` acotado por regex `^[A-Za-z0-9_-]{4,64}$`) y `EstadoCicloVidaResponse` (`estado`, `clientes_activos`, `auto_apagado_activo`).
- **`presentation/routes.py`:**
  - Helper de seguridad `_validar_origen_loopback(request: Request)`: verifica `request.client.host in {"127.0.0.1", "::1", "testclient"}`; de lo contrario lanza `HTTPException(status_code=403, detail="Acceso restringido a conexiones locales.")` (`RNF-19`).
  - Helper `_extraer_client_id_beacon(request: Request)`: lee el cuerpo con tope de `512` bytes y acepta tanto `application/json` como `text/plain` (formato estándar de `navigator.sendBeacon`), validando el `client_id` contra `SolicitudSistemaClienteRequest` (`RNF-21`).
  - `POST /api/v1/sistema/heartbeat`: valida loopback, registra latido en `app.state.gestor_ciclo_vida` y responde `200 OK` rápido.
  - `POST /api/v1/sistema/cerrando`: valida loopback, notifica cierre de `client_id` en `app.state.gestor_ciclo_vida` y responde `200 OK` rápido.
  - **Protección de escrituras Excel (`RNF-20`):** envolver la ejecución de `POST /api/v1/registrar`, `POST /api/v1/registrar-lote`, `POST /api/v1/registros/limpiar` y `POST /api/v1/archivos/crear-hoy` con `with gestor.operacion_critica():`.

### 2.6 Actualización de `presentation/static/app.js` (y opcionalmente `index.html`)

- **Identificador por pestaña:** función `obtenerClientIdPestana()` que lee o genera un ID en `sessionStorage` (`crypto.randomUUID()` con fallback seguro hexadecimal si `randomUUID` no estuviera disponible). Usar `sessionStorage` hace que cada pestaña tenga su propio ID único y que una recarga `F5` conserve la misma identidad de pestaña.
- **Heartbeat periódico:** al iniciar la app, envía inmediatamente `POST /api/v1/sistema/heartbeat` (con `keepalive: false`, silencioso ante errores transitorios) y programa `setInterval(..., 5000)` cada `5 s`.
- **Señal de cierre con `navigator.sendBeacon`:** registra listener en `window.addEventListener("pagehide", notificarCierrePestana)` y respaldo deduplicado (bandera `cierreNotificado`) en `beforeunload`, enviando `new Blob([JSON.stringify({ client_id })], { type: "text/plain;charset=UTF-8" })` a `/api/v1/sistema/cerrando`. No se usa `unload` para preservar `bfcache`.
- **Opción de botón discreto "Salir" en cabecera (pendiente de Compuerta Humana 1):** si el usuario lo aprueba, se añade un botón compacto en la cabecera (sin alterar `#panel-lector-hid`) que notifica `/api/v1/sistema/cerrando` y muestra un aviso limpio de cierre en curso / intenta `window.close()`.

### 2.7 Actualización de `scripts/compilar_exe.ps1` y `.gitignore`

- **`scripts/compilar_exe.ps1`:** agregar `"--noconsole"` al arreglo `$ArgumentosPyInstaller` (junto a `--onedir`, `--noconfirm`, `--clean`, etc.) y actualizar el mensaje informativo de consola a `Compilando ejecutable con PyInstaller (--onedir --noconsole)...`.
- **`.gitignore`:** agregar explícitamente `logs/` (además de `*.log` ya existente) para evitar que el directorio de logs operativos sea rastreado por Git.

---

## 3. Plan de Implementación por Fases

| Fase | Alcance | Archivos |
| :---: | :--- | :--- |
| **Fase 1** | Núcleo de infraestructura de ciclo de vida y logging seguro sin consola | `src/suministros_app/infrastructure/runtime/__init__.py`, `gestor_ciclo_vida.py`, `logging_archivo.py`, `config.py`, `.env.example` |
| **Fase 2** | Endpoints `/api/v1/sistema/*`, guarda de escrituras Excel y composición | `src/suministros_app/presentation/schemas.py`, `routes.py`, `main.py` |
| **Fase 3** | Arranque oculto, instancia única y Uvicorn programático | `run_app.py`, `scripts/compilar_exe.ps1`, `.gitignore` |
| **Fase 4** | Cliente web (`heartbeat` + `pagehide`/`sendBeacon` y botón opcional según aprobación) | `src/suministros_app/presentation/static/app.js` (y `index.html`/`styles.css` solo si se aprueba botón "Salir") |
| **Fase 5** | Validación integral: `@tester` -> `@qa-frontend` -> `@seguridad` -> `@revisor` | `tests/test_gestor_ciclo_vida.py`, `tests/test_logging_archivo.py`, `tests/test_sistema_endpoints.py`, `tests/test_run_app.py` |

---

## 4. Plan de Pruebas y Calidad (Sin Ruptura sobre `169/169`)

1. **`@tester` (Baseline + Nuevas Pruebas + Linters):**
   - Confirmar Baseline `169/169` en verde y `ruff check src tests run_app.py` = 0 errores.
   - Nuevas pruebas unitarias y de integración rápidas (reloj inyectado, sin esperas reales):
     - **`GestorCicloVidaServidor`:**
       - Recarga `F5`: `notificar_cierre` seguido de `registrar_heartbeat` antes de los `8 s` **cancela** el apagado.
       - Multi-pestaña: cerrar 1 de 2 pestañas **no** inicia apagado mientras la otra siga enviando `heartbeat`.
       - Cierre real: cerrar última pestaña + avanzar reloj `>= 8 s` dispara `on_apagar()` exactamente una vez.
       - Inactividad sin `sendBeacon`: avanzar reloj `>= 20 s` sin latidos + gracia dispara `on_apagar()`.
       - **Protección de escritura Excel activa:** si una operación está dentro de `with gestor.operacion_critica():`, vencer la gracia **no** apaga el servidor hasta que la escritura finalice.
     - **Endpoints `/api/v1/sistema/heartbeat` y `/api/v1/sistema/cerrando`:**
       - Aceptan `application/json` y `text/plain` (formato `sendBeacon`) con `200 OK`.
       - Rechazan con `403 Forbidden` cuando `request.client.host` es una IP remota (ej. `192.168.1.50`).
       - Rechazan `client_id` inválido o cuerpo > 512 bytes (`400`/`422`).
     - **`logging_archivo.py`:** prueba simulando `sys.stdout = None` y `sys.stderr = None` verificando que `asegurar_streams_estandar()` y `configurar_logging_operativo()` crean `logs/app.log` y escriben sin lanzar `AttributeError`.
     - **`run_app.py`:** pruebas de `instancia_activa_en_url()` (200 OK -> abre navegador y retorna sin arrancar Uvicorn), `debe_activar_auto_apagado()` (desactivado en `pytest`/`CI` y con `--sin-auto-apagado`; activado en `sys.frozen`) y construcción de `uvicorn.Config(..., log_config=None)`.
2. **`@qa-frontend` (Navegador Chrome real):**
   - Verificar en navegador real que la página carga sin errores JS/404, dispara `POST /api/v1/sistema/heartbeat` (`200 OK`), sobrevive a recarga `F5` sin caída, y mantiene intacta la caja del **Modo Pistola Lectora (`#panel-lector-hid`)**.
3. **`@seguridad` (Auditoría AppSec):**
   - Verificar restricción loopback `403`, ausencia de secretos en `logs/app.log`, límites de payload y sesiones en memoria (anti-DoS local) y seguridad del script PowerShell `--noconsole`.
4. **`@revisor` (Auditoría Final):**
   - Verificar cumplimiento SOLID (SRP), cobertura de evidencia literal y `git status` sin commits/pushes no autorizados.

---

## 5. Compuerta Humana 1 — Confirmaciones Solicitadas al Usuario

Antes de pasar a `@implementador`, confirma por favor estos **2 detalles**:

1. **Tiempo de gracia tras cerrar la última pestaña:** ¿Apruebas **`8 segundos`** (tolera recargas `F5`/`Ctrl+F5` sin caídas y apaga el `.exe` oculto en ~8–10 s tras cerrar el navegador), o prefieres otro valor (ej. `5 s` o `10 s`)?
2. **Botón discreto "Salir" en la cabecera:** ¿Deseas **solo** el cierre automático al cerrar las pestañas del navegador, o prefieres agregar también un botón discreto **"Salir"** en la cabecera superior para apagar la app manualmente en un clic?
