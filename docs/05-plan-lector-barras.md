# 05 — Plan de Arquitectura e Implementación: Modo Lector de Código de Barras (Pistola USB/Bluetooth HID)

**Proyecto:** `App_Suministros_Vacios` — Identificación de Seriales de Suministros Vacíos y Registro en Excel  
**Modo de proyecto:** *Brownfield* (Sistema Existente en evolución — cero rupturas)  
**Rama Git activa:** `feat/ajsute-ui-conexion-y-configuracion-de-lector-de-barras`  
**Responsable:** Subagente `@orquestador`  
**Documentos base:** [`docs/04-requerimientos-lector-barras.md`](04-requerimientos-lector-barras.md) · [`docs/03-arquitectura-propuesta.md`](03-arquitectura-propuesta.md)

---

## 1. Fuentes Técnicas Oficiales Validadas

Todas las decisiones de este diseño se respaldan en especificaciones y documentación oficial verificada:

| Estándar / Tecnología | Referencia Oficial | Aplicación en esta Arquitectura |
| :--- | :--- | :--- |
| **ANSI MH10.8.2 / ISO/IEC 15418** (Data Identifiers) | Estándar ANSI MH10.8.2 adoptado internacionalmente por ISO/IEC 15418 e ISO/IEC 15434 (estructura de códigos 1D/2D con identificadores `S`, `1P` y delimitadores de control `<RS>`, `<GS>`, `<EOT>`). | Define la normalización determinista de lecturas HID: Data Identifier `S` / `(S)` para números de serie (ej. `SCAB250972E8E -> CAB250972E8E`) y `1P` / `(P)` para *Manufacturer Part Number* (ej. `1P78C4UK0 -> 78C4UK0`). |
| **MDN Web Audio API** (`AudioContext`, `OscillatorNode`, `GainNode`) | MDN Web Docs — Web Audio API & Autoplay Policy (`AudioContext.state === "suspended"` y `audioCtx.resume()` tras gesto de usuario). | Generación 100% offline de tonos diferenciados (éxito, duplicado, error) sin archivos `.mp3`/`.wav` externos, usando `GainNode` para evitar *clicks* y degradación silenciosa si el navegador restringe audio. |
| **OWASP CSV / Formula Injection & Input Validation** | OWASP Web Security Testing Guide (*Testing for CSV Injection*) y OWASP Input Validation Cheat Sheet. | Validación estricta por *allowlist* (`^[A-Z0-9\-_/.]+$`), rechazo autoritativo de prefijos peligrosos (`=`, `+`, `-`, `@`, `\t`, `\r`, `\n` y variantes *full-width* `＝`, `＋`, `－`, `＠`) en cliente y servidor, y renderizado DOM exclusivo con `textContent` (cero `innerHTML`). |

---

## 2. Arquitectura SOLID *Brownfield* (Sin Ruptura)

Para garantizar **SRP (Single Responsibility Principle)**, evitar inflar módulos existentes (`app.js` ya cuenta con 1,153 líneas) y preservar intactas las **106 pruebas actuales**, la funcionalidad se aísla en **dos módulos nuevos dedicados** (uno en Dominio Python y otro en Frontend JS) con cambios mínimos y estrictamente aditivos en los archivos existentes.

### 2.1 Diagrama de Componentes e Integración

```mermaid
flowchart LR
    subgraph Frontend ["Frontend (presentation/static & templates)"]
        UI["index.html + styles.css<br/>(Conmutador Fotos / Pistola + Panel HID)"]
        HID["lector_hid.js (NUEVO)<br/>Normalizador HID · Audio WebAPI ·<br/>Focus Lock · Cola FIFO Auto-guardar"]
        APP["app.js (Extension minima)<br/>Cache Map seriales SP ·<br/>Soporte items sin foto en tabla-lote"]
    end

    subgraph Backend ["Backend FastAPI (presentation -> application -> domain)"]
        RT["routes.py + schemas.py<br/>Reutiliza /registrar-lote, /registrar, /registros<br/>+ POST /api/v1/lector/interpretar (NUEVO)"]
        DOM_HID["domain/lector_hid.py (NUEVO)<br/>normalizar_serial_hid() · normalizar_pn_hid()"]
        DOM_EX["domain/sanitizador.py +<br/>domain/parser_etiqueta.py +<br/>domain/catalogo_pn.py (SIN RUPTURA)"]
        UC["RegistrarLoteUseCase /<br/>RegistrarSuministroUseCase (REUTILIZADOS)"]
    end

    UI --> HID
    HID <--> APP
    APP -->|"Cola (1 clic) o Auto-guardar (FIFO)"| RT
    RT --> DOM_HID
    DOM_HID --> DOM_EX
    RT --> UC
    UC --> DOM_EX
```

### 2.2 Inventario de Archivos Nuevos vs. Modificaciones Mínimas

| Acción | Archivo | Responsabilidad Única (SRP) | Riesgo de Regresión |
| :---: | :--- | :--- | :---: |
| **CREAR** | `src/suministros_app/domain/lector_hid.py` | Servicio puro de dominio para interpretar lecturas crudas de pistola HID: limpieza de caracteres de control (`\r`, `\n`, `\t`, ASCII `< 0x20`, `<GS>`/`<RS>`/`<EOT>`), remoción de prefijos ANSI MH10.8.2 (`(S)`, `S` en Lexmark reutilizando `PATRON_BARCODE_DI_LEXMARK`, `S/N:`, `1P`, `(P)`, `P/N:`), validación OWASP delegando en `sanitizador.py` e inferencia de `TipoSuministro` vía `catalogo_pn.py`. | **Nulo** |
| **CREAR** | `src/suministros_app/presentation/static/lector_hid.js` | Módulo JS autocontenido (`window.LectorHidModule`) que encapsula: (1) normalizador local `< 10 ms` sincronizado con el dominio, (2) `SintetizadorAudioHid` con Web Audio API, (3) gestión de *Focus Lock* inteligente (`RNF-08`), (4) modo 2 pasos (`PN -> Serial`) y (5) cola FIFO secuencial (concurrencia `1`) para *Auto-guardar*. | **Nulo** |
| **EXTENDER** | `src/suministros_app/presentation/schemas.py` | Agregar 2 DTOs aditivos (`SolicitudInterpretarHidRequest`, `ResultadoInterpretarHidResponse`) sin tocar ningún DTO existente. | **Muy Bajo** |
| **EXTENDER** | `src/suministros_app/presentation/routes.py` | Agregar endpoint ligero `POST /api/v1/lector/interpretar` que delega en `domain/lector_hid.py`. Todos los endpoints existentes permanecen intactos. | **Muy Bajo** |
| **EXTENDER** | `src/suministros_app/presentation/templates/index.html` | Añadir conmutador de modo (*Fotografías* vs. *Pistola Lectora*), sección `#panel-lector-hid` con atributos `data-testid` estables y carga de `/static/lector_hid.js` (defer) antes de `app.js`. | **Bajo** |
| **EXTENDER** | `src/suministros_app/presentation/static/app.js` | (1) Mantener `estado.serialesEnSp` (`Map<SERIAL, numero_fila>`) actualizado dentro de `actualizarTarjetasKpiYTabla`, (2) soportar ítems con `origen: "pistola"` y `previewUrl: null` en `tabla-lote` (insignia `Pistola` en lugar de miniatura y protección en `URL.revokeObjectURL` y Lightbox), (3) conectar `ControladorLectorHid` mediante callbacks. | **Bajo** |
| **EXTENDER** | `src/suministros_app/presentation/static/styles.css` | Añadir estilos al final del archivo para tabs de modo, panel HID, indicador de foco activo/pausado, tarjeta de último escaneo e insignia `Pistola`. Sin modificar reglas previas. | **Nulo** |

---

## 3. Detalle Técnico de Diseño

### 3.1 Dominio Puro: `src/suministros_app/domain/lector_hid.py`
- **Entidad inmutable:** `ResultadoLecturaHid(frozen=True)` con campos `valor_crudo`, `valor_normalizado`, `tipo_dato` (`"serial" | "pn"`), `prefijo_removido: str | None`, `tipo_producto_inferido: TipoSuministro | None`, `es_valido: bool`, `motivo_error: str | None`.
- **Reglas de limpieza y seguridad (`OWASP` + `ANSI MH10.8.2`):**
  1. Descarta sufijos de transporte de pistola (`\r`, `\n`, `\t` en extremos) y espacios laterales.
  2. Rechaza de inmediato cualquier cadena que, tras `strip()` externo, inicie con `=`, `+`, `-`, `@` (o equivalentes *full-width* `＝`, `＋`, `－`, `＠`) o contenga `\r`/`\n`/`\t` internos (defensa contra *Formula Injection* y *separator injection*).
  3. Elimina caracteres de control no imprimibles restantes (`< 0x20`, `0x7F`, incluyendo separadores ISO/IEC 15434).
  4. **Para `SERIAL` (`normalizar_serial_hid`):**
     - Remueve `(S)` (insensible a mayúsculas), `S/N:`, `SN:`, `SERIAL:`.
     - Si coincide con `PATRON_BARCODE_DI_LEXMARK` (`^S(CA[A-Z0-9]{8,14})$`, importado desde `domain/parser_etiqueta.py` como fuente única de verdad), remueve el Data Identifier `S`.
     - Valida el resultado final invocando **`normalizar_serial()`** de `domain/sanitizador.py` (mayúsculas, `^[A-Z0-9\-_/.]+$`, máx. 64 caracteres).
  5. **Para `PN` (`normalizar_pn_hid`):**
     - Remueve `1P` (ANSI MH10.8.2 *Supplier Part Number*, cuando el resto cumple patrón de PN alfanumérico de ≥ 4 caracteres), `(1P)`, `(P)`, `P/N:`, `PN:`.
     - Valida el resultado final invocando **`normalizar_pn()`** de `domain/sanitizador.py` (mayúsculas, máx. 40 caracteres).
     - Infiere `tipo_producto_inferido` llamando a `inferir_tipo_desde_pn()` de `domain/catalogo_pn.py`.

### 3.2 Reutilización del Backend y Endpoint Ligero Opcional
- **Cero duplicación de persistencia:**
  - **Modo Cola de Revisión (por defecto):** Persiste todo el lote en **1 solo clic** usando `POST /api/v1/registrar-lote` (`RegistrarLoteUseCase`: un único respaldo en `_respaldos/`, expansión automática de filas preservando estilos y `=SUM(...)`, y sanitización OWASP autoritativa).
  - **Modo Auto-guardar (opcional):** Persiste cada lectura usando `POST /api/v1/registrar` (`RegistrarSuministroUseCase`) encolado secuencialmente en el cliente (concurrencia `1`).
  - **Detección de duplicados contra `SP`:** Reutiliza `GET /api/v1/registros?archivo=...` que ya se ejecuta al cargar/cambiar archivo y tras cada guardado; `app.js` indexa `estado.serialesEnSp` en memoria (`O(1)` por escaneo, `< 1 ms`).
- **Endpoint ligero `POST /api/v1/lector/interpretar`:**
  - Recibe `{ "valor_crudo": "...", "tipo_dato": "serial" | "pn" }` y devuelve `ResultadoInterpretarHidResponse`.
  - Permite pruebas de contrato API del normalizador HID y reutilización por otros clientes, **sin introducir latencia de red** en el bucle `< 100 ms` del navegador.

### 3.3 Experiencia de Operador y Resiliencia en `lector_hid.js`
- **Captura HID (`Enter` y `Tab`):** Escucha `keydown` en `#input-lector-serial` (y `#input-lector-pn`); intercepta `Enter` y `Tab` con `ev.preventDefault()` para procesar de inmediato, limpiar el campo y mantener el foco sin cambiar de control ni recargar la página.
- ***Focus Lock* inteligente (`RNF-08`):**
  - Mientras la pestaña *Pistola Lectora* esté activa, muestra un indicador claro (`Lector listo — escuchando` en verde vs. `Pausado — haz clic aquí para reactivar` en ámbar).
  - Si el operador interactúa con controles de configuración (`selector-archivo-excel`, `TIPO`, `PN`, `CANT`, botones o edición inline en `tabla-lote`) o si se abre un modal (`modal-duplicado`, `modal-limpiar-sp`, `modal-visor-foto`), el foco **no se secuestra**. Al finalizar o pulsar el banner de reactivación, retorna al input de captura.
- **Feedback sonoro (`Web Audio API`):**
  - `AudioContext` inicializado perezosamente y reactivado con `audioCtx.resume()` en el primer gesto del usuario.
  - Tres patrones audibles cortos: éxito (`880 Hz`, `85 ms`), duplicado (`330 Hz` doble pulso) y error (`190 Hz`, `220 ms`), con toggle visible *Sonido beep* y degradación silenciosa ante cualquier bloqueo del navegador.
- **Cola FIFO en Modo Auto-guardar (`RNF-09`):**
  - Procesa peticiones `POST /api/v1/registrar` una a la vez (`concurrencia = 1`) evitando bloqueos concurrentes sobre el `.xlsx` en Windows.
  - Si el backend responde `HTTP 423` (Excel abierto) o error de red, detiene la cola FIFO de forma segura y ofrece el serial fallido visible (o lo conserva en la cola de revisión) para reintentar sin volver a escanear físicamente la caja.
- **Convivencia con Lightbox de fotos (`RF-20`):**
  - En `tabla-lote`, los ítems provenientes de pistola muestran una insignia `Pistola` (sin `<img>` ni `previewUrl`), y la navegación del visor Lightbox (`Anterior`/`Siguiente`) solo recorre los ítems que sí tienen fotografía.

---

## 4. Plan de Implementación por Fases

1. **Fase 0 — Baseline obligatorio (`@tester`):**
   - Ejecutar `ruff check src tests` y `pytest -v` antes de modificar código (verificar **106/106 en verde**).
2. **Fase 1 — Dominio y API (`@implementador`):**
   - Crear `src/suministros_app/domain/lector_hid.py`.
   - Extender `presentation/schemas.py` y `presentation/routes.py` con `POST /api/v1/lector/interpretar`.
3. **Fase 2 — Frontend modular HID (`@implementador`):**
   - Crear `src/suministros_app/presentation/static/lector_hid.js`.
   - Extender `index.html`, `app.js` y `styles.css` manteniendo el modo *Fotografías* intacto y agregando el conmutador + `#panel-lector-hid` con `data-testid` estables.
4. **Fase 3 — Verificación Funcional y Regresión (`@tester`):**
   - Crear `tests/unit/test_lector_hid.py` (ANSI `(S)`, `SCAB...`, `1P...`, `(P)...`, caracteres de control, OWASP Formula Injection, inferencia de `TIPO` desde catálogo HVQ).
   - Crear `tests/integration/test_api_lector_hid.py` (endpoint `/api/v1/lector/interpretar` + persistencia en lote y registro directo con respaldo único y `=SUM(...)` preservado).
   - Ejecutar `ruff check src tests` (0 errores) y `pytest -v` (106 Baseline + nuevos tests = 100% en verde).
5. **Fase 4 — QA Visual y E2E en Navegador Real (`@qa-frontend`):**
   - Validar en navegador real: cambio de modo *Fotografías* ↔ *Pistola Lectora*, consola JS limpia (0 errores), ráfaga HID con `Enter` y `Tab` (`SCAB250972E8E` → `CAB250972E8E`), detección de duplicado en cola y contra hoja `SP`, flujo 2 pasos `PN → Serial`, modo *Auto-guardar* y regresión visual del flujo de fotos + Lightbox.
6. **Fase 5 — Auditorías Finales (`@seguridad` y `@revisor`):**
   - Verificación OWASP (Formula Injection, XSS `textContent`) y cumplimiento SOLID/SRP sin commits no autorizados.

---

## 5. Preguntas de Confirmación — Compuerta Humana 1

Antes de autorizar al `@implementador`, por favor confirma estas 3 decisiones operativas:

1. **Modo de operación por defecto:** ¿Confirmas que el Modo Lector inicie en **Cola de Revisión** (acumula lecturas en la tabla y guarda todo en Excel en 1 clic con respaldo único), dejando **Auto-guardar al escanear** como un interruptor opcional desactivado por defecto?
2. **Feedback sonoro (`Web Audio API`):** ¿Confirmas activar el **sonido beep** por defecto (tono agudo de éxito / tono grave de duplicado o error) con un control visible para silenciarlo en cualquier momento?
3. **Flujo opcional de 2 pasos (`PN → Serial`):** ¿Confirmas incluir el interruptor opcional **Escaneo en 2 pasos (`PN` luego `Serial`)**, manteniendo **Solo Serial** (con `TIPO`/`PN` fijos para el grupo actual) como modo por defecto?
