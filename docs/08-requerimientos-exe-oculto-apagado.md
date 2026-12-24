# 08 — Requerimientos: Ejecución Oculta de `.exe` (Sin Consola), Instancia Única y Auto-Apagado Limpio al Cerrar Navegador

**Proyecto:** `App_Suministros_Vacios` — Identificación de Seriales de Suministros Vacíos y Registro en Excel  
**Modo de proyecto:** *Brownfield* (Sistema Existente en evolución, v`0.3.2`)  
**Rama Git verificada:** `chore/version-dinamica-y-script-exe`  
**Responsable:** Subagente `@analista`  
**Documentos base relacionados:** [`docs/06-requerimientos-ui-header-exe.md`](06-requerimientos-ui-header-exe.md) · [`docs/07-plan-ui-header-exe.md`](07-plan-ui-header-exe.md)

---

## 1. Contexto *Brownfield* y Diagnóstico Verificado

### 1.1 Solicitud del Usuario

> *"necesito que al momento de ejecutar el .exe se abre una ventana de cmd con el server activo, y eso no es transparente para el usuario necesito que esa ventana se ejecute pero de forma oculta adicional que cuando cierra la app desde el navegador se cierre el cmd y se apague el servidor que se estaba corriendo, muestrame un plan."*

### 1.2 Hallazgos Literales en el Código Actual

La inspección en solo lectura de los artefactos actuales en la rama `chore/version-dinamica-y-script-exe` confirma los siguientes puntos exactos:

| Componente | Archivo y Líneas Verificadas | Estado Actual Detectado | Brecha / Riesgo Técnico |
| :--- | :--- | :--- | :--- |
| **Compilación PyInstaller** | `scripts/compilar_exe.ps1` (L128-L141) | `$ArgumentosPyInstaller` usa `--onedir`, `--noconfirm`, `--clean`, `--icon`, `--name`, `--add-data`, `--copy-metadata` y `--collect-all zxingcpp`, **sin `--noconsole` / `--windowed`**. | Windows crea y mantiene visible una ventana negra de consola (`cmd`) durante toda la ejecución de `App_Suministros_Vacios.exe`. |
| **Arranque Uvicorn y streams** | `run_app.py` (L56-L76) | Invoca `uvicorn.run(app, host=settings.app_host, port=settings.app_port, reload=False)` usando el `log_config` por defecto de Uvicorn y sin referencia a `uvicorn.Server`. | Al compilar con `--noconsole` en Windows, `sys.stdout` y `sys.stderr` son `None`. El formateador por defecto de Uvicorn llama a `.isatty()` sobre los streams y falla al arrancar (`AttributeError: 'NoneType' object has no attribute 'isatty'`). Además, `uvicorn.run()` no expone el control `server.should_exit = True` para apagado programático limpio. |
| **Detección de instancia única** | `run_app.py` (L56-L76) | No verifica si ya existe una instancia escuchando en `app_host:app_port` antes de iniciar Uvicorn. | Si el usuario hace doble clic en el `.exe` nuevamente mientras ya corre en segundo plano (invisible sin consola), el segundo proceso falla silenciosamente por puerto ocupado (`WinError 10048`) y el usuario no ve su navegador abrirse. |
| **Configuración de ciclo de vida** | `src/suministros_app/config.py` (L24-L30) y `.env.example` (L1-L6) | Solo declara `app_host`, `app_port` y `app_abrir_navegador`. No existen parámetros de auto-apagado, ventana de gracia ni timeouts de `heartbeat`. | No es posible activar/desactivar el auto-apagado (`APP_AUTO_APAGADO`), ajustarlo por entorno ni garantizar su desactivación automática en pruebas (`pytest`) y CI/CD. |
| **Composition Root y estado** | `src/suministros_app/presentation/main.py` (L128-L185) | `crear_app()` instancia casos de uso y los adjunta a `app.state`, pero no registra un coordinador de ciclo de vida de clientes ni seguimiento de escrituras activas en Excel. | El servidor desconoce si quedan pestañas abiertas o si hay una escritura crítica en `.xls`/`.xlsx` en curso al momento de solicitar apagado. |
| **Rutas API** | `src/suministros_app/presentation/routes.py` (L127-L279) | Expone `/api/v1/health`, `/api/v1/archivos`, `/api/v1/registrar`, `/api/v1/registrar-lote`, `/api/v1/registros/limpiar`, etc. No existen endpoints de ciclo de vida (`/api/v1/sistema/heartbeat`, `/api/v1/sistema/cerrando`). | El navegador no tiene canal HTTP para reportar presencia activa ni señalizar cierre de pestaña/ventana. |
| **Frontend JS** | `src/suministros_app/presentation/static/app.js` (L1-L1259) | Inicializa catálogo PN y archivos Excel (L1257-L1258), pero no genera un identificador de sesión de pestaña, no envía `heartbeat` periódico ni registra eventos `pagehide` / `beforeunload` con `navigator.sendBeacon`. | Al cerrar el navegador, el servidor Uvicorn queda corriendo indefinidamente en segundo plano consumiendo puerto y memoria. |
| **Rutas operativas externas** | `src/suministros_app/runtime_paths.py` (L30-L38) | `obtener_directorio_base_operativo()` devuelve `Path(sys.executable).resolve().parent` en modo congelado y `Path.cwd().resolve()` en desarrollo. | Base idónea y ya validada para alojar la carpeta de logs rotativos (`logs/app.log`) fuera de `sys._MEIPASS`. |

---

## 2. Requerimientos Funcionales (RF-29 a RF-36)

*(Continúa la numeración oficial desde `RF-28` de [`docs/06-requerimientos-ui-header-exe.md`](06-requerimientos-ui-header-exe.md)).*

### Bloque A — Ejecución 100% Oculta (Sin Consola) y Logging Seguro

| ID | Requerimiento | Prioridad |
| :--- | :--- | :---: |
| **RF-29** | **Compilación sin ventana de consola (`--noconsole`):** Actualizar `scripts/compilar_exe.ps1` para incluir el parámetro `--noconsole` (equivalente a `--windowed`) en los argumentos de PyInstaller, de modo que al ejecutar `App_Suministros_Vacios.exe` desde el Escritorio o el Explorador de Windows no se abra ninguna ventana `cmd` visible. | Crítica |
| **RF-30** | **Logging seguro a archivo rotativo compatible con `stdout`/`stderr = None`:** Configurar un sistema de logging en archivo rotativo (`RotatingFileHandler`, codificación UTF-8, con tamaño máximo y conteo de respaldos acotados) bajo `<directorio_base_operativo>/logs/app.log` y suministrar un `log_config` explícito a Uvicorn que **no dependa de `sys.stdout` ni `sys.stderr`** cuando el proceso corre sin consola (`sys.stdout is None` o `sys.stderr is None`). En ejecución interactiva con consola (desarrollo), podrá mantener salida en consola además del archivo o según configuración. | Crítica |

### Bloque B — Auto-Apagado Limpio del Servidor Tolerante a Recargas (`F5` / `Ctrl+F5`)

| ID | Requerimiento | Prioridad |
| :--- | :--- | :---: |
| **RF-31** | **Endpoints de ciclo de vida del sistema:** Exponer en FastAPI los endpoints: (a) `POST /api/v1/sistema/heartbeat` para registrar/renovar el latido de una pestaña activa identificada por `client_id`, y (b) `POST /api/v1/sistema/cerrando` para notificar de forma no bloqueante (compatible con `navigator.sendBeacon`) que una pestaña está cerrándose o descargándose. | Crítica |
| **RF-32** | **Cliente web con `heartbeat` y `navigator.sendBeacon`:** En `static/app.js` (o módulo dedicado cargado por `index.html`), generar un `client_id` único por pestaña (persistido en `sessionStorage` para identificar la misma pestaña tras recarga o regenerado limpiamente), enviar `POST /api/v1/sistema/heartbeat` de forma periódica (ej. cada `5s`) y al cargar la página, y enviar `POST /api/v1/sistema/cerrando` mediante `navigator.sendBeacon` en el evento `pagehide` (con respaldo `beforeunload` deduplicado). | Crítica |
| **RF-33** | **Ventana de gracia anti-falsos apagados (`F5` / `Ctrl+F5` y multi-pestaña):** Cuando el servidor recibe `/api/v1/sistema/cerrando` de la última pestaña activa (o cuando todas las pestañas activas expiran por ausencia de `heartbeat` tras el timeout configurado), **no debe apagar el servidor inmediatamente**. Debe iniciar una **ventana de gracia configurable** (ej. `8s` por defecto): si durante esa ventana llega un nuevo `heartbeat` (como ocurre en una recarga `F5` / `Ctrl+F5` o si el usuario abre otra pestaña), el apagado pendiente se **cancela automáticamente**. Si existen múltiples pestañas abiertas y el usuario cierra solo una, el servidor permanece activo mientras al menos otra pestaña siga reportando `heartbeat`. | Crítica |
| **RF-34** | **Apagado limpio del servidor Uvicorn y del proceso `.exe`:** Al cumplirse la ventana de gracia sin clientes activos (y sin escrituras Excel en curso), el coordinador debe señalar la detención ordenada del servidor (`server.should_exit = True` sobre `uvicorn.Server`), permitiendo cerrar sockets y tareas limpiamente para que el proceso `App_Suministros_Vacios.exe` finalice con código `0` sin dejar procesos huérfanos en Windows. | Crítica |
| **RF-35** | **Control configurable y desactivación automática en tests/CI:** Incorporar variables tipadas en `Settings` (`config.py`) y `.env.example`: `APP_AUTO_APAGADO` (`bool`), `APP_APAGADO_GRACIA_SEGUNDOS` (`float`/`int`), `APP_HEARTBEAT_TIMEOUT_SEGUNDOS` (`float`/`int`) y `APP_ARRANQUE_GRACIA_SEGUNDOS` (margen inicial mientras el navegador termina de abrir la primera pestaña). El auto-apagado debe quedar **desactivado automáticamente** cuando se ejecuten pruebas (`PYTEST_CURRENT_TEST` presente o `CI=true`), cuando `APP_AUTO_APAGADO=false`, o cuando se pase un flag CLI explícito (ej. `--sin-auto-apagado`). | Alta |

### Bloque C — Detección de Instancia Única

| ID | Requerimiento | Prioridad |
| :--- | :--- | :---: |
| **RF-36** | **Detección de instancia única y reutilización del servidor activo:** Antes de iniciar Uvicorn en `run_app.py`, verificar si ya existe una instancia saludable de `App_Suministros_Vacios` escuchando en `http://{host_local}:{app_port}` (mediante comprobación de puerto/socket local y verificación rápida contra `GET /api/v1/health`). Si ya está corriendo: (a) abrir la URL local en el navegador predeterminado (si `app_abrir_navegador` está activo y no se pasó `--no-browser`), (b) registrar el evento en el log rotativo, y (c) finalizar la segunda instancia limpiamente con código `0` sin intentar enlazar nuevamente el puerto ni mostrar errores al usuario. | Alta |

---

## 3. Requerimientos No Funcionales (RNF-19 a RNF-25)

*(Continúa la numeración oficial desde `RNF-18` de [`docs/06-requerimientos-ui-header-exe.md`](06-requerimientos-ui-header-exe.md)).*

| ID | Categoría | Especificación Verificable |
| :--- | :--- | :--- |
| **RNF-19** | **Seguridad de endpoints de ciclo de vida (OWASP — Control de Acceso)** | Los endpoints `POST /api/v1/sistema/heartbeat` y `POST /api/v1/sistema/cerrando` deben validar que la IP del cliente (`request.client.host`) pertenezca estrictamente a *loopback* (`127.0.0.1`, `::1`, o `testclient` exclusivamente en entorno de pruebas Starlette/FastAPI) y rechazar cualquier otro origen con `HTTP 403 Forbidden`. |
| **RNF-20** | **Integridad transaccional de archivos Excel durante apagado** | El mecanismo de auto-apagado **nunca** debe interrumpir una operación activa de escritura en Excel (`/api/v1/registrar`, `/api/v1/registrar-lote`, `/api/v1/registros/limpiar`, `/api/v1/archivos/crear-hoy`). Debe existir un contador/guarda seguro ante concurrencia (`threading.Lock` o `asyncio` lock) que registre escrituras en curso y posponga la señal `should_exit = True` hasta que todas las escrituras y sus respaldos atómicos hayan finalizado. |
| **RNF-21** | **Prevención de DoS local y sanitización de payload** | El `client_id` recibido en `heartbeat` y `cerrando` debe validarse (longitud máxima acotada, p. ej. 64 caracteres alfanuméricos/guiones) y el registro en memoria de sesiones activas debe tener tope máximo y purga automática de sesiones expiradas para evitar crecimiento no acotado de memoria. Los endpoints deben aceptar tanto `application/json` como `text/plain` (payload enviado por `navigator.sendBeacon`) con límite estricto de tamaño de cuerpo. |
| **RNF-22** | **Estabilidad de `RotatingFileHandler` en Windows** | El archivo de log (`logs/app.log`) debe crearse automáticamente en `obtener_directorio_base_operativo() / "logs"`, rotar con límite acotado (ej. `2 MB`, hasta `3` respaldos), y nunca registrar secretos ni el contenido de `.env` (como `GEMINI_API_KEY`). |
| **RNF-23** | **Ausencia de procesos huérfanos y tiempo de cierre acotado** | Tras cerrar la última pestaña del navegador, el proceso `App_Suministros_Vacios.exe` debe finalizar de forma determinista una vez transcurrida la ventana de gracia (ej. `<= 10–12 s` en total con gracia de `8 s`) sin requerir intervención del Administrador de Tareas. |
| **RNF-24** | **Cero regresiones en UI y suite de pruebas existente** | Los cambios en `app.js`, `routes.py`, `main.py`, `config.py` y `run_app.py` no deben alterar la caja del **Modo Pistola Lectora** (`#panel-lector-hid`) ni romper las pruebas unitarias/integración existentes en `tests/`. |
| **RNF-25** | **Testabilidad determinista sin esperas reales largas** | La lógica del coordinador de ciclo de vida (latido, expiración, cancelación por `F5`, espera por escritura Excel activa, restricción `127.0.0.1`) y la detección de instancia única deben ser 100% testeables con reloj inyectable/simulado y `monkeypatch` en `pytest` en milisegundos, sin abrir navegadores reales ni matar el proceso de `pytest`. |

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-11 — Ejecución transparente del `.exe` sin ventana de consola
**Como** usuario operador en Windows,  
**quiero** hacer doble clic en `App_Suministros_Vacios.exe` y que se abra directamente la aplicación en mi navegador sin ver una ventana negra de `cmd`,  
**para** usar el sistema como una aplicación de escritorio transparente y sin riesgo de cerrar accidentalmente la consola.

**Criterios de Aceptación:**
- **Dado** que el ejecutable fue compilado mediante `scripts/compilar_exe.ps1` con `--noconsole`,  
  **cuando** el usuario lanza `App_Suministros_Vacios.exe`,  
  **entonces** no aparece ninguna ventana de consola (`cmd`) y el navegador predeterminado se abre automáticamente en `http://127.0.0.1:8000`.
- **Dado** que `sys.stdout` y `sys.stderr` son `None` en modo `--noconsole`,  
  **cuando** Uvicorn y FastAPI arrancan y procesan solicitudes,  
  **entonces** no ocurre ningún `AttributeError` por `.isatty()` y los eventos/errores se escriben correctamente en `<dir_exe>/logs/app.log` con rotación automática.

### HU-12 — Auto-apagado limpio al cerrar el navegador sin interrumpir recargas (`F5`)
**Como** usuario operador,  
**quiero** que el servidor local y el proceso `.exe` se cierren automáticamente cuando cierro la aplicación en el navegador, pero sin caerse si presiono `F5` o `Ctrl+F5` para recargar la página,  
**para** no dejar procesos ocultos consumiendo recursos ni perder la sesión al refrescar la vista.

**Criterios de Aceptación:**
- **Dado** que la aplicación está abierta en una pestaña del navegador y `APP_AUTO_APAGADO=true`,  
  **cuando** el usuario presiona `F5` o `Ctrl+F5`,  
  **entonces** el navegador envía `/api/v1/sistema/cerrando`, inicia la recarga y envía un nuevo `/api/v1/sistema/heartbeat` dentro de la ventana de gracia, cancelando el apagado pendiente y manteniendo el servidor activo sin errores de conexión.
- **Dado** que la aplicación está abierta en dos pestañas simultáneamente,  
  **cuando** el usuario cierra solo una de ellas,  
  **entonces** el servidor sigue activo mientras la pestaña restante continúa enviando `heartbeat`.
- **Dado** que el usuario cierra la última (o única) pestaña/ventana del navegador,  
  **cuando** transcurre la ventana de gracia configurada sin nuevos `heartbeat` y sin escrituras Excel activas,  
  **entonces** el servidor Uvicorn ejecuta un apagado limpio (`should_exit = True`) y el proceso `App_Suministros_Vacios.exe` termina por completo.

### HU-13 — Reapertura inteligente cuando el `.exe` ya está corriendo (Instancia Única)
**Como** usuario operador,  
**quiero** que si vuelvo a hacer doble clic en el acceso directo del Escritorio mientras la aplicación ya está activa en segundo plano, simplemente se abra la app en mi navegador,  
**para** no recibir fallos silenciosos por puerto ocupado ni duplicar servidores.

**Criterios de Aceptación:**
- **Dado** que `App_Suministros_Vacios.exe` ya está escuchando y saludable en `http://127.0.0.1:8000` (`GET /api/v1/health` responde `200 OK`),  
  **cuando** el usuario ejecuta una segunda instancia de `App_Suministros_Vacios.exe`,  
  **entonces** la segunda instancia detecta el servidor activo, abre `http://127.0.0.1:8000` en el navegador y finaliza limpiamente con código `0` sin interferir con la instancia original.

### HU-14 — Protección de escrituras en Excel y seguridad local en el ciclo de vida
**Como** responsable de integridad de datos y seguridad,  
**quiero** que los endpoints de ciclo de vida solo acepten tráfico local (`127.0.0.1`) y que el servidor nunca se apague en medio de una escritura de Excel,  
**para** evitar corrupción de planillas `.xls`/`.xlsx` y bloqueos indebidos desde la red.

**Criterios de Aceptación:**
- **Dado** una petición hacia `POST /api/v1/sistema/heartbeat` o `POST /api/v1/sistema/cerrando` originada desde una IP distinta de loopback (`127.0.0.1` / `::1`),  
  **cuando** FastAPI procesa la solicitud,  
  **entonces** responde `HTTP 403 Forbidden` y no modifica el estado del coordinador de ciclo de vida.
- **Dado** que el usuario dispara un registro masivo (`/api/v1/registrar-lote`) y cierra inmediatamente la pestaña del navegador,  
  **cuando** vence la ventana de gracia mientras la escritura en Excel sigue en curso,  
  **entonces** el coordinador espera a que finalice la escritura y el respaldo del archivo antes de apagar el servidor Uvicorn.

---

## 5. Flujo de Ciclo de Vida Completo (Diagrama Mermaid)

```mermaid
sequenceDiagram
    autonumber
    actor Usuario as Usuario Windows
    participant Exe as App_Suministros_Vacios.exe (--noconsole)
    participant Log as logs/app.log (Rotativo)
    participant Server as Uvicorn + FastAPI (127.0.0.1:8000)
    participant Coord as Coordinador Ciclo de Vida
    participant Nav as Navegador Web (app.js)

    rect rgb(235, 245, 255)
        note over Usuario,Nav: Fase 1 — Arranque oculto e Instancia Única
        Usuario->>Exe: Doble clic en acceso directo (.exe)
        Exe->>Log: Configura RotatingFileHandler (sin stdout/stderr)
        Exe->>Server: Comprueba GET /api/v1/health en 127.0.0.1:8000
        alt Instancia ya activa (200 OK)
            Exe->>Nav: webbrowser.open("http://127.0.0.1:8000")
            Exe->>Log: Registra reutilización de instancia existente
            Exe-->>Usuario: Segunda instancia termina limpio (exit 0)
        else Sin instancia previa
            Exe->>Server: Inicia uvicorn.Server (sin ventana cmd)
            Exe->>Nav: Programa webbrowser.open("http://127.0.0.1:8000")
            Nav->>Server: GET / (carga UI + genera client_id en sessionStorage)
            Nav->>Server: POST /api/v1/sistema/heartbeat {client_id}
            Server->>Coord: Valida IP 127.0.0.1 y registra cliente activo
            Server-->>Nav: 200 OK
        end
    end

    rect rgb(240, 253, 244)
        note over Usuario,Nav: Fase 2 — Recarga F5 / Ctrl+F5 (NO apaga servidor)
        Usuario->>Nav: Presiona F5 / Ctrl+F5
        Nav->>Server: sendBeacon POST /api/v1/sistema/cerrando {client_id}
        Server->>Coord: Marca cliente cerrando e inicia ventana de gracia (ej. 8s)
        Nav->>Server: GET / (nueva carga tras F5)
        Nav->>Server: POST /api/v1/sistema/heartbeat {client_id}
        Server->>Coord: Registra latido y CANCELA apagado pendiente
        Server-->>Nav: 200 OK (servidor sigue activo)
    end

    rect rgb(254, 242, 242)
        note over Usuario,Nav: Fase 3 — Cierre real del navegador y apagado limpio
        Usuario->>Nav: Cierra última pestaña / ventana del navegador
        Nav->>Server: sendBeacon POST /api/v1/sistema/cerrando {client_id}
        Server->>Coord: Sin clientes activos -> inicia ventana de gracia (8s)
        Note over Coord: Transcurre ventana de gracia sin nuevos heartbeats
        Coord->>Coord: Verifica contador escrituras_excel_activas == 0
        alt Escritura Excel en curso
            Coord->>Coord: Espera finalización de escritura y respaldo atómico
        end
        Coord->>Server: Señala server.should_exit = True
        Server->>Log: Registra apagado limpio del servidor
        Server-->>Exe: Finaliza bucle Uvicorn ordenadamente
        Exe-->>Usuario: Proceso .exe termina limpio (sin procesos huérfanos)
    end
```

---

## 6. Matriz de Impacto Esperado (Solo Diagnóstico)

| Archivo | Tipo de Cambio Previsto | Detalle del Impacto |
| :--- | :--- | :--- |
| `scripts/compilar_exe.ps1` | Modificar | Agregar `--noconsole` a `$ArgumentosPyInstaller` para eliminar la ventana `cmd` al ejecutar el `.exe`. |
| `src/suministros_app/config.py` | Modificar | Añadir campos tipados `app_auto_apagado`, `app_apagado_gracia_segundos`, `app_heartbeat_timeout_segundos` y `app_arranque_gracia_segundos`. |
| `.env.example` | Modificar | Documentar las nuevas variables de auto-apagado y sus valores recomendados. |
| Módulo de logging / ciclo de vida (a diseñar por `@orquestador`) | Nuevo | Configurar `RotatingFileHandler` + `log_config` seguro sin `isatty()` para `--noconsole`, y coordinador de sesiones/latidos + guarda de escrituras Excel activas (SRP). |
| `src/suministros_app/presentation/main.py` | Modificar | Instanciar e inyectar el coordinador de ciclo de vida en `app.state` durante `crear_app()`. |
| `src/suministros_app/presentation/routes.py` | Modificar | Añadir `POST /api/v1/sistema/heartbeat` y `POST /api/v1/sistema/cerrando` restringidos a `127.0.0.1`/`::1`, y envolver las rutas de escritura Excel con la guarda de escrituras activas. |
| `src/suministros_app/presentation/static/app.js` | Modificar | Implementar envío de `heartbeat` periódico con `client_id` por pestaña y notificación `navigator.sendBeacon` en `pagehide`/`beforeunload`. |
| `run_app.py` | Modificar | Implementar detección de instancia única (`GET /api/v1/health` local), inicializar logging seguro, ejecutar `uvicorn.Server` controlable y enlazar la señal de apagado limpio (`server.should_exit = True`) desactivada en tests/CI. |
| `tests/` (a cubrir por `@tester`) | Nuevo / Modificar | Pruebas unitarias e integración para coordinador de ciclo de vida (F5 vs cierre real, multi-pestaña, escritura activa, rechazo IP remota `403`), instancia única y `log_config` con `stdout`/`stderr = None`. |
