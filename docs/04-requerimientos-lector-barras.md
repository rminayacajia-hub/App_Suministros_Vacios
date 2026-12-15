# 04 — Requerimientos: Modo Lector de Código de Barras (Pistola USB/Bluetooth HID)

**Proyecto:** `App_Suministros_Vacios` — Identificación de Seriales de Suministros Vacíos y Registro en Excel  
**Modo de proyecto:** *Brownfield* (Sistema Existente en evolución)  
**Rama Git verificada:** `feat/ajsute-ui-conexion-y-configuracion-de-lector-de-barras`  
**Responsable:** Subagente `@analista`  
**Documentos base relacionados:** [`docs/01-requerimientos-e-historias.md`](01-requerimientos-e-historias.md) · [`docs/02-arquitectura-y-flujos.md`](02-arquitectura-y-flujos.md) · [`docs/03-arquitectura-propuesta.md`](03-arquitectura-propuesta.md)

---

## 1. Contexto *Brownfield* y Objetivo de la Mejora

### 1.1 Estado Actual Verificado
La aplicación ya opera de forma estable en modo local 100% offline (`FastAPI` + `HTML/CSS/JS` Vanilla + `openpyxl`/`pywin32`) con:
- **Carga individual de 1 fotografía** (`POST /api/v1/escanear` -> formulario `form-registro` -> `POST /api/v1/registrar`).
- **Carga por lotes de 2 a 50+ fotografías** (`panel-lote` con concurrencia, visor Lightbox `modal-visor-foto`, asignación masiva de `TIPO`/`PN` y persistencia atómica con respaldo único vía `POST /api/v1/registrar-lote`).
- **Dominio reutilizable:** `domain/sanitizador.py` (defensa OWASP contra *Excel Formula Injection* y validación de caracteres seguros), `domain/parser_etiqueta.py` (limpieza de Data Identifier ANSI `(S)` / `S` en etiquetas Lexmark como `SCAB250972E8E -> CAB250972E8E`) y `domain/catalogo_pn.py` (catálogo HVQ con inferencia automática de `TIPO DE PRODUCTO` desde `PN`).
- **Lectura en tiempo real de la hoja `SP`:** `GET /api/v1/registros?archivo=...` devuelve todas las filas existentes, sus seriales, espacios libres y totales.

### 1.2 Necesidad del Usuario y Alcance
El operador dispone de un **lector físico de código de barras (pistola USB o Bluetooth en modo teclado HID)** que inyecta la cadena leída seguida de un sufijo `Enter` (`\r`/`\n`) o `Tab` (`\t`).

El objetivo es incorporar un **Modo Lector de Código de Barras** que permita registrar decenas de suministros consecutivos (*bip, bip, bip...*) **sin necesidad de tomar fotografías**, manteniendo **cero regresiones** sobre los flujos actuales de carga individual y por lotes de fotos.

---

## 2. Requerimientos Funcionales (RF-11 a RF-20)

*(Continúa la numeración oficial desde `RF-10` de [`docs/01-requerimientos-e-historias.md`](01-requerimientos-e-historias.md)).*

| ID | Requerimiento | Prioridad |
| :--- | :--- | :---: |
| **RF-11** | **Panel dedicado de Modo Lector de Código de Barras (HID):** La interfaz debe ofrecer un acceso claro (pestaña o conmutador de modo: *Fotografías* vs. *Pistola Lectora*) que habilite un panel optimizado para lectura continua con pistola USB/Bluetooth HID, sin ocultar ni degradar el acceso al flujo actual de fotos individuales y por lotes. | Alta |
| **RF-12** | **Configuración del contexto del grupo actual:** Antes de iniciar una ráfaga de lecturas, el operador debe poder seleccionar el `TIPO DE PRODUCTO` (`Tóner`, `Unidad de imagen`, `Fusor`) y opcionalmente definir el `PN` (con autocompletado del catálogo HVQ `catalogo-pn-datalist` e inferencia automática del `TIPO DE PRODUCTO` cuando el `PN` exista en el catálogo) y `CANT` (por defecto `1`). Estos valores se aplican automáticamente a cada serial escaneado hasta que el operador los cambie. | Alta |
| **RF-13** | **Captura continua de lecturas HID con sufijo `Enter` o `Tab`:** El campo de captura del lector debe aceptar la entrada emulada de teclado de la pistola y disparar el procesamiento automáticamente al recibir la tecla `Enter` o `Tab` (sin recargar la página ni cambiar el foco a otro botón), limpiando el campo de inmediato para la siguiente lectura. | Alta |
| **RF-14** | **Normalización ANSI y validación de seguridad por lectura:** Cada cadena leída por la pistola debe limpiarse automáticamente: (a) eliminar espacios extremos y caracteres de control no imprimibles (`\r`, `\n`, `\t`, ASCII `< 0x20`), (b) remover prefijos ANSI MH10.8.2 `(S)` o Data Identifier `S` ante seriales Lexmark (ej. `SCAB250972E8E` -> `CAB250972E8E`, `(S)CAB250972E8E` -> `CAB250972E8E`) y prefijos explícitos (`S/N:`, `SN:`), (c) convertir a mayúsculas, y (d) rechazar entradas que representen *Excel Formula Injection* (`=`, `+`, `-`, `@`, `\t`, `\r`, `\n`) o contengan caracteres fuera de `^[A-Z0-9\-_/.]+$` o longitud > 64. | Alta |
| **RF-15** | **Soporte opcional para escaneo de código de barras de `PN`:** Si el suministro o su caja posee un segundo código de barras con el Part Number (`PN`), el operador debe poder: (a) escanearlo directamente en el campo `PN` del grupo actual (limpiando prefijos como `1P`, `(P)`, `P/N:` y devolviendo automáticamente el foco al campo de lectura de `SERIAL`), o (b) activar un modo opcional de lectura *PN + Serial* por unidad donde el primer *bip* captura el `PN` (auto-infiriendo `TIPO DE PRODUCTO` si está en el catálogo HVQ) y el segundo *bip* captura el `SERIAL`. | Media |
| **RF-16** | **Modo Cola de Revisión (recomendado y activo por defecto):** Cada lectura válida se agrega en vivo a la tabla de cola del lote con su `SERIAL`, `TIPO DE PRODUCTO`, `PN`, `CANT` y estado (`Listo` / `Duplicado`), mostrando el contador actualizado en el botón `Registrar lote en Excel (N)`. El operador puede editar cualquier campo inline, quitar filas o aplicar cambios masivos y guardar todo el lote en Excel en **1 solo clic** (`POST /api/v1/registrar-lote`, con un único respaldo previo en `_respaldos/`). Los ítems provenientes de pistola deben identificarse visualmente (ej. insignia `Pistola` / ícono de código de barras) sin requerir miniatura de foto. | Alta |
| **RF-17** | **Opción de Registro Directo (Auto-guardar):** Debe existir un conmutador opcional (*Auto-guardar al escanear*, **desactivado por defecto**) que, al activarse, persiste cada lectura válida directamente en la hoja `SP` (`POST /api/v1/registrar`) inmediatamente después del `Enter`/`Tab`, actualizando KPIs y la tabla en vivo de la hoja `SP` sin pasos adicionales. Si el archivo está bloqueado (`HTTP 423`) o hay un error, debe notificar claramente y no perder el último serial leído. | Media |
| **RF-18** | **Detección de duplicados en tiempo real (doble nivel):** Al leer un serial con la pistola, el sistema debe verificar inmediatamente si ya existe: (1) en la **cola de revisión actual**, o (2) en las filas ya registradas de la **hoja `SP` del Excel activo**. Ante un duplicado, debe emitir alerta visual y sonora inmediata, impedir la duplicación silenciosa en la cola (o marcarlo claramente sin incrementar duplicados válidos) y, en Modo Auto-guardar, respetar la política de duplicados (`HTTP 409`) sin sobrescribir ni duplicar filas inadvertidamente. | Alta |
| **RF-19** | **Retroalimentación visual y sonora inmediata por escaneo:** Cada lectura debe mostrar un indicador destacado del **último serial escaneado** (con código limpio, estado: *Agregado*, *Registrado*, *Duplicado* o *Inválido*, y contador de sesión) acompañado de tonos diferenciados opcionales (Web Audio API: tono agudo corto de éxito vs. tono grave doble de alerta/duplicado) con un control visible para activar/silenciar el sonido. | Media |
| **RF-20** | **Convivencia sin regresiones con el flujo de fotografías:** Todas las funcionalidades existentes (carga individual por clic/drag & drop, análisis `zxing-cpp` + Tesseract, carga por lotes de 50+ fotos, Lightbox de miniaturas, creación del archivo diario `Suministros_Vacios_HVQ_DD-MM-YYYY.xlsx`, limpieza segura de hoja `SP` y expansión automática de filas preservando formato y `=SUM(...)`) deben continuar operando exactamente igual. | Alta |

---

## 3. Requerimientos No Funcionales (RNF-07 a RNF-12)

*(Continúa la numeración oficial desde `RNF-06` de [`docs/01-requerimientos-e-historias.md`](01-requerimientos-e-historias.md)).*

| ID | Categoría | Especificación Verificable |
| :--- | :--- | :--- |
| **RNF-07** | **Latencia de lectura (`< 100 ms`)** | En **Modo Cola de Revisión**, el ciclo completo desde que la pistola envía `Enter`/`Tab` hasta que el serial se normaliza, valida contra duplicados (cola + caché en memoria de `SP`), se inserta en la tabla, suena el feedback y el input queda limpio y listo para el siguiente disparo debe completarse en **`< 100 ms`** en el cliente (sin viajes de red bloqueantes por lectura). |
| **RNF-08** | **Foco automático permanente (*Focus Lock* inteligente)** | Mientras el Modo Lector esté activo y no haya un modal abierto (`modal-duplicado`, `modal-limpiar-sp`, `modal-visor-foto`), el foco debe retornar automáticamente al campo de captura del lector tras cada lectura o interacción que no requiera edición en otro campo. Si el usuario hace clic explícitamente en controles de configuración (`selector-archivo-excel`, `TIPO`, `PN`, `CANT` o inputs inline de la tabla), el foco debe respetarse hasta que termine o pulse *"Volver a escuchar pistola"*, mostrando además un indicador visual claro de estado del foco (`Lector listo — escuchando` vs. `Pausado — clic aquí para reactivar`). |
| **RNF-09** | **Resiliencia en ráfagas HID y concurrencia** | El sistema debe tolerar ráfagas rápidas de la pistola (múltiples lecturas por segundo) y caracteres de control residuales (`\r`, `\n`, `\t`, prefijos de escáner). En **Modo Auto-guardar**, las solicitudes `POST /api/v1/registrar` deben encolarse secuencialmente en el cliente (concurrencia `1`) para evitar condiciones de carrera o bloqueos simultáneos sobre el mismo archivo Excel en Windows. |
| **RNF-10** | **Seguridad en profundidad (OWASP)** | La sanitización contra *Excel Formula Injection* y la normalización ANSI deben aplicarse tanto en cliente (para feedback `< 100 ms`) como de forma autoritativa en el backend (`domain/sanitizador.py` / caso de uso de registro). Toda renderización del texto leído en el DOM debe usar exclusivamente `textContent` / nodos DOM (prohibido `innerHTML`) para prevenir XSS. |
| **RNF-11** | **Operación 100% offline y cero drivers extra** | El Modo Lector debe funcionar con cualquier pistola USB o Bluetooth configurada en modo teclado HID estándar (emulación de teclado) sin instalar SDKs propietarios ni requerir conexión a internet; el feedback sonoro debe generarse localmente mediante `Web Audio API` (con degradación silenciosa si el navegador bloquea audio). |
| **RNF-12** | **Mantenibilidad (SOLID) y testabilidad** | La regla pura de normalización de códigos leídos por pistola (ANSI `(S)`/`S`, `1P`/`(P)`/`PN`, caracteres de control) debe residir en la capa de **Dominio** como función/servicio puro sin dependencias de UI, con pruebas unitarias dedicadas y atributos `data-testid` estables en todos los nuevos controles de la interfaz. |

---

## 4. Historias de Usuario (HU-04 a HU-08)

*(Continúa la numeración oficial desde `HU-03` de [`docs/01-requerimientos-e-historias.md`](01-requerimientos-e-historias.md)).*

### HU-04: Escaneo rápido por ráfaga en Modo Cola de Revisión
> **Como** operador de recolección de suministros con pistola USB/Bluetooth,  
> **quiero** seleccionar el `TIPO DE PRODUCTO` (y opcionalmente el `PN`) del grupo actual y escanear varios suministros seguidos en cola,  
> **para** revisar el conteo y guardar todo el lote en Excel con un solo clic sin tomar fotografías.

**Criterios de aceptación:**
- [ ] Al activar el Modo Lector, el campo de captura recibe foco automático y muestra el indicador `Lector listo`.
- [ ] Tras seleccionar `TIPO DE PRODUCTO` (ej. `Tóner`) y opcionalmente `PN` (ej. `78C4UK0`), cada lectura seguida de `Enter` o `Tab` agrega una fila en la cola del lote con esos valores y `CANT = 1` en `< 100 ms`.
- [ ] El campo de captura se limpia automáticamente y mantiene el foco listo para la siguiente pistola lectura.
- [ ] Al pulsar `Registrar lote en Excel (N)`, se persisten todos los ítems en una sola operación (`POST /api/v1/registrar-lote`) con un único respaldo en `_respaldos/`, actualizando KPIs y la tabla `SP`.

### HU-05: Limpieza automática de prefijos ANSI y protección contra inyección
> **Como** operador que escanea etiquetas Lexmark con Data Identifier ANSI,  
> **quiero** que el sistema limpie automáticamente prefijos como `(S)` o `S` (ej. `SCAB250972E8E` -> `CAB250972E8E`) y bloquee lecturas malformadas o fórmulas,  
> **para** que en la columna `SERIAL` del Excel solo se guarden seriales limpios y seguros.

**Criterios de aceptación:**
- [ ] Al escanear `SCAB250972E8E` + `Enter`, el valor agregado a la cola (o guardado) es `CAB250972E8E`.
- [ ] Al escanear `(S)CAB250972E8E` + `Tab`, el valor normalizado es `CAB250972E8E`.
- [ ] Caracteres de control (`\r`, `\n`, `\t`) enviados por la pistola son descartados antes de validar.
- [ ] Si se escanea una cadena que inicia con `=`, `+`, `-`, `@` (ej. `=CMD|' /C calc'!A0`) o caracteres inválidos, el sistema la rechaza inmediatamente con aviso visual/sonoro y no la agrega a la cola ni al Excel.

### HU-06: Detección de duplicados en tiempo real (Cola y Excel activo)
> **Como** operador que escanea decenas de cajas en ráfaga,  
> **quiero** recibir una alerta inmediata (visual y sonora) si paso la pistola dos veces por el mismo suministro o por uno que ya está en el Excel activo,  
> **para** evitar registros repetidos sin tener que revisar manualmente toda la hoja `SP`.

**Criterios de aceptación:**
- [ ] Si el serial ya existe en la cola de revisión actual, el sistema muestra alerta visual (`Duplicado en cola`), emite tono de advertencia y no crea una segunda fila duplicada por accidente.
- [ ] Si el serial ya existe en la columna `H` de la hoja `SP` del archivo Excel activo, el sistema muestra alerta visual indicando el número de fila existente en `SP` y emite tono de advertencia.
- [ ] Tras la alerta de duplicado, el input se limpia y recupera el foco automáticamente para no interrumpir el escaneo de las siguientes cajas.

### HU-07: Escaneo opcional de código de barras de `PN`
> **Como** operador con suministros que traen un código de barras de `PN` además del `SERIAL`,  
> **quiero** poder escanear el `PN` con la misma pistola para rellenar el campo `PN` e inferir automáticamente el `TIPO DE PRODUCTO`,  
> **para** no tener que teclear el número de parte manualmente.

**Criterios de aceptación:**
- [ ] Al enfocar el campo `PN` del lector y escanear un código de barras de `PN` (ej. `78C4UK0`, `1P78C4UK0` o `(P)78C4UK0` + `Enter`), el sistema limpia el prefijo, asigna `78C4UK0`, infiere `Tóner` desde el catálogo HVQ y devuelve automáticamente el foco al campo de `SERIAL`.
- [ ] Si el operador activa el modo opcional *Escaneo en 2 pasos (PN -> Serial)*, el primer escaneo actualiza `PN` (y `TIPO` si aplica) y el segundo escaneo registra el `SERIAL` con ese `PN`, alternando automáticamente para la siguiente caja.

### HU-08: Registro Directo opcional (Auto-guardar)
> **Como** operador que procesa suministros ya verificados uno por uno,  
> **quiero** poder activar una opción de *Auto-guardar al escanear* (desactivada por defecto),  
> **para** que cada lectura válida se guarde inmediatamente en la hoja `SP` del Excel activo.

**Criterios de aceptación:**
- [ ] La opción *Auto-guardar* inicia desactivada por defecto (prevalece el Modo Cola de Revisión).
- [ ] Con *Auto-guardar* activo, al escanear un serial válido y no duplicado se ejecuta secuencialmente `POST /api/v1/registrar`, se actualiza la tabla `SP` y los KPIs, y se muestra confirmación con la fila escrita.
- [ ] Si llegan varias lecturas rápidas mientras una escritura en Excel está en curso, se procesan en orden (cola FIFO con concurrencia `1`) sin pérdida de lecturas ni corrupción del archivo.
- [ ] Si el Excel está abierto en Microsoft Excel (`HTTP 423`), se muestra advertencia clara y se conserva el serial fallido visible o en cola para reintentar sin volver a escanear la caja.

---

## 5. Flujos de Proceso (Diagramas Mermaid)

### 5.1 Flujo General del Modo Lector de Código de Barras

```mermaid
flowchart TD
    A["Operador activa Modo Lector HID"] --> B["Selecciona Archivo Excel activo y contexto (TIPO, PN opcional, CANT=1)"]
    B --> C{"Modo de captura"}
    C -->|"Solo Serial (por defecto)"| D["Foco automatico en Input Lector"]
    C -->|"2 pasos: PN luego Serial"| P1["Escanea codigo PN -> limpia prefijo -> infiere TIPO"]
    P1 --> D

    D --> E["Pistola envia cadena + Enter o Tab"]
    E --> F["Normalizar lectura (sin control chars, ANSI (S)/S, MAYUS)"]
    F --> G{"Valido y seguro (OWASP Formula Injection)?"}
    G -->|"No"| ERR["Alerta visual roja + tono error -> Limpiar input y mantener foco"]
    G -->|"Si"| H{"Duplicado en Cola o en Hoja SP?"}
    H -->|"Si"| DUP["Alerta visual ambar + tono duplicado (indica fila SP o cola) -> Limpiar input y mantener foco"]
    H -->|"No"| M{"Auto-guardar activo?"}

    M -->|"No (Modo Cola por defecto)"| Q["Agregar a tabla de lote en vivo (< 100ms) + tono exito + contador++"]
    Q --> D
    Q -->|"Operador pulsa Registrar lote (1 clic)"| RL["POST /api/v1/registrar-lote (1 respaldo unico)"]
    RL --> UPD["Actualizar KPIs y tabla hoja SP"]

    M -->|"Si (Registro Directo)"| FIFO["Encolar escritura secuencial FIFO (concurrencia 1)"]
    FIFO --> RS["POST /api/v1/registrar"]
    RS --> UPD
    RS --> D
```

### 5.2 Diagrama de Secuencia: Cola de Revisión vs. Auto-guardar

```mermaid
sequenceDiagram
    actor Op as Operador (Pistola HID)
    participant UI as Frontend (app.js)
    participant API as FastAPI (/api/v1)
    participant Dom as Dominio (Sanitizador + Parser)
    participant Xls as Repositorio Excel (Hoja SP)

    Note over UI,API: Al seleccionar archivo Excel, UI mantiene Set en memoria de seriales en SP
    UI->>API: GET /api/v1/registros?archivo=activo.xlsx
    API->>Xls: Leer hoja SP
    Xls-->>UI: Filas actuales + seriales existentes (cache en memoria)

    rect rgb(235, 248, 255)
        Note over Op,UI: Opcion A — Modo Cola de Revision (Recomendado por defecto, < 100ms)
        loop Cada suministro (bip, bip, bip...)
            Op->>UI: Inyecta "SCAB250972E8E" + Enter
            UI->>UI: Limpia control chars + ANSI "S" -> "CAB250972E8E"
            UI->>UI: Valida formato/OWASP y verifica duplicado (Cola + Set SP)
            alt Valido y no duplicado
                UI-->>Op: Agrega a cola lote + beep exito + limpia input + mantiene foco
            else Duplicado o invalido
                UI-->>Op: Alerta visual + tono advertencia + limpia input + mantiene foco
            end
        end
        Op->>UI: Clic en "Registrar lote en Excel (N)"
        UI->>API: POST /api/v1/registrar-lote
        API->>Dom: normalizar_serial() + normalizar_pn() (autoritativo)
        API->>Xls: 1 respaldo unico + escribir lote + expandir filas si aplica
        Xls-->>API: ResultadoRegistroLote
        API-->>UI: Resumen lote + refresco GET /api/v1/registros
    end

    rect rgb(245, 243, 255)
        Note over Op,Xls: Opcion B — Modo Auto-guardar (Opcional, cola FIFO concurrencia 1)
        Op->>UI: Inyecta "SCAB250972E99" + Enter
        UI->>UI: Normaliza y valida localmente (< 100ms), encola FIFO
        UI->>API: POST /api/v1/registrar (secuencial)
        API->>Dom: normalizar_serial() + normalizar_pn()
        API->>Xls: Respaldo + escribir fila + expandir si aplica
        Xls-->>API: ResultadoRegistro (fila escrita)
        API-->>UI: Confirmacion + actualiza Set SP, KPIs y tabla
        UI-->>Op: Feedback visual/sonoro + foco listo en input
    end
```

---

## 6. Inventario de Impacto *Brownfield* (Insumo para `@orquestador`)

Los siguientes puntos de integración existentes han sido verificados en `src/suministros_app/` y sirven de base para el diseño técnico de `@orquestador`:

1. **Capa de Dominio (`src/suministros_app/domain/`):**
   - `sanitizador.py`: Ya provee `normalizar_serial()`, `normalizar_pn()` y `es_valor_formula_peligrosa()`. Evaluar incorporar una función pura dedicada (o extender sin romper contratos) para limpieza de prefijos ANSI `(S)` / `S` / `1P` / `(P)` en lecturas HID, reutilizando las mismas constantes de `parser_etiqueta.py` para evitar divergencia de reglas entre fotos y pistola.
   - `catalogo_pn.py`: Reutilizable tal cual para inferir `TIPO DE PRODUCTO` al escanear `PN`.
2. **Capa de Aplicación (`src/suministros_app/application/`):**
   - `registrar_lote.py` (`RegistrarLoteUseCase`) y `registrar_suministro.py` (`RegistrarSuministroUseCase`): Ya soportan todas las reglas de respaldo, expansión de filas y duplicados; no requieren duplicación de lógica de persistencia.
3. **Capa de Presentación (`src/suministros_app/presentation/`):**
   - `routes.py` y `schemas.py`: Los endpoints existentes (`/api/v1/registros`, `/api/v1/catalogo-pn`, `/api/v1/registrar`, `/api/v1/registrar-lote`) cubren el almacenamiento; `@orquestador` evaluará si conviene exponer un endpoint ligero opcional de normalización/validación o mantener la regla sincronizada en cliente + validación autoritativa en los endpoints de registro.
   - `templates/index.html`, `static/app.js`, `static/styles.css`: Incorporar el selector/panel de Modo Lector HID, gestión de foco inteligente, caché en memoria `Set` de seriales presentes en la hoja `SP` (actualizada en cada `actualizarTarjetasKpiYTabla`), soporte de ítems sin foto en la tabla `tabla-lote` (para compartir la cola de revisión sin romper el visor Lightbox de fotos), feedback Web Audio API y cola FIFO para Modo Auto-guardar.
4. **Suite de Pruebas (`tests/`):**
   - `@tester` deberá añadir pruebas unitarias para la normalización HID (ANSI `(S)`/`S`, `1P`/`(P)`, caracteres de control, *Formula Injection*) y pruebas de integración asegurando 0 regresiones sobre la suite existente.
