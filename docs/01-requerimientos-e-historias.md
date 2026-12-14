# 01 — Requerimientos Funcionales, No Funcionales e Historias de Usuario

**Proyecto:** App de Identificación de Seriales de Suministros Vacíos y Registro en Excel  
**Versión del documento:** 1.0 (Levantamiento inicial)

---

## 1. Objetivo del Sistema

Permitir al usuario cargar una o más fotografías de suministros vacíos (**tóner**, **unidad de imagen** o **fusor**), identificar automáticamente el **número de serie (`SERIAL`)** del suministro presente en la etiqueta de la foto y registrarlo en la columna **`SERIAL` (columna `H`)** de la hoja **`SP`** del archivo Excel ubicado en la carpeta `Suministros_Vacios/`, preservando el formato original de la plantilla e insertando automáticamente nuevas filas con el mismo formato y datos base cuando las filas disponibles se agoten.

---

## 2. Requerimientos Funcionales (RF)

| ID | Requerimiento | Prioridad |
| :--- | :--- | :---: |
| **RF-01** | **Carga de fotografía de suministro:** La aplicación debe permitir cargar imágenes desde el equipo (formatos `.jpg`, `.jpeg`, `.png`, `.webp`, y opcionalmente captura desde cámara) mediante selector de archivo o arrastrar y soltar (*drag & drop*). | Alta |
| **RF-02** | **Identificación del serial del suministro:** El sistema debe analizar la fotografía cargada para extraer el **número de serie (`SERIAL`)** de etiquetas de **tóner**, **unidad de imagen** y **fusor** (soportando detección de código de barras/QR y reconocimiento óptico de texto / visión). | Alta |
| **RF-03** | **Clasificación y extracción auxiliar (si está visible):** Cuando la etiqueta lo permita, sugerir el tipo de suministro (`Tóner`, `Unidad de Imagen`, `Fusor`) y, de ser identificable, el Part Number (`PN`), permitiendo al usuario completar o ajustar `TIPO DE PRODUCTO`, `PN` y `CANT` (por defecto `1`). | Media |
| **RF-04** | **Previsualización y validación humana antes de escribir:** Antes de modificar el Excel, la app debe mostrar la foto cargada, el serial detectado (con candidatos alternativos si hay múltiples códigos en la etiqueta) y permitir editarlo manualmente antes de confirmar el registro. | Alta |
| **RF-05** | **Selección y lectura del archivo Excel en `Suministros_Vacios/`:** La app debe detectar los archivos Excel (`.xls` / `.xlsx`) dentro de la carpeta `Suministros_Vacios/`, abrir la hoja `SP` e identificar la primera fila disponible cuya celda en la columna `H` (`SERIAL`) esté vacía (iniciando desde la fila `9`). | Alta |
| **RF-06** | **Escritura en la columna `SERIAL` y campos de la fila:** Al confirmar, el sistema debe escribir el serial detectado en la celda `H{fila}` correspondiente (y los campos opcionales confirmados en `I{fila}`, `J{fila}`, `K{fila}` según definición del usuario). | Alta |
| **RF-07** | **Incremento automático de filas preservando formato:** Cuando todas las filas pre-existentes (inicialmente filas `9..16`) tengan `SERIAL` ocupado, el sistema debe insertar automáticamente una nueva fila **antes de la fila de totales (`K{total}`)**, copiando íntegramente: (a) bordes, fuentes, alineación, relleno y formato de fecha de la fila anterior (`B:K`), (b) los datos fijos de recolección (`B:G`: Fecha, SP, Contacto, Teléfono, Dirección, Ciudad), y (c) actualizando el rango de la fórmula `=SUM(K9:K{N-1})` en la fila de totales. | Alta |
| **RF-08** | **Detección de duplicados:** Antes de registrar un serial, el sistema debe verificar si ese mismo serial ya existe en la columna `H` de la hoja `SP` y alertar al usuario para evitar registros repetidos accidentales. | Media |
| **RF-09** | **Respaldo automático previo a escritura:** Antes de guardar cambios sobre el archivo Excel destino, el sistema debe generar una copia de seguridad automática (con marca de tiempo en una subcarpeta de respaldos) para prevenir pérdida de datos o corrupción del archivo. | Alta |
| **RF-10** | **Historial de sesión y visualización de registros actuales:** La interfaz debe mostrar una tabla en tiempo real con las filas registradas en la hoja `SP` (al menos fila, `SERIAL`, `TIPO DE PRODUCTO`, `PN`, `CANT`) y un resumen del conteo de filas ocupadas vs. disponibles. | Media |

---

## 3. Requerimientos No Funcionales (RNF)

| ID | Categoría | Especificación |
| :--- | :--- | :--- |
| **RNF-01** | **Integridad de formato Excel** | El archivo resultante debe conservar intactos el título combinado `B6:K6`, encabezados `B8:K8`, bordes `b1111`, formato de fecha `d-mmm-yy`, logo/imagen incrustada, fórmula de suma en `K{total}` y la hoja `Hoja1`. |
| **RNF-02** | **Seguridad de archivos** | Validar extensión, tamaño máximo de imagen (ej. <= 15 MB) y *magic bytes* de cada archivo cargado; impedir *path traversal* restringiendo la escritura estrictamente a la carpeta `Suministros_Vacios/`. |
| **RNF-03** | **Privacidad y operación local** | Si se utiliza reconocimiento local (código de barras + Tesseract OCR), la app debe operar 100% sin conexión a internet. Si el usuario opta por un modelo de visión IA en la nube, las claves API deberán residir exclusivamente en `.env` (nunca en código fuente). |
| **RNF-04** | **Usabilidad** | Flujo completo de carga de foto -> verificación de serial -> registro en Excel en no más de 3 clics, con mensajes claros en español y retroalimentación visual de estado. |
| **RNF-05** | **Mantenibilidad (SOLID)** | Separar estrictamente la lógica de reconocimiento de imagen (interfaz/estrategia intercambiable), la lógica de manipulación de Excel (adaptador) y la capa de presentación (UI). |
| **RNF-06** | **Manejo de bloqueo de archivo** | Si el archivo Excel se encuentra abierto en Microsoft Excel por el usuario en el momento de guardar, la app debe detectarlo limpiamente y mostrar un mensaje claro solicitando cerrar el archivo (o manejarlo vía COM sin corromperlo). |

---

## 4. Historias de Usuario (con Criterios de Aceptación)

### HU-01: Identificación de serial desde fotografía
> **Como** operador de recolección de suministros,  
> **quiero** cargar una foto de la etiqueta de un tóner, unidad de imagen o fusor,  
> **para** obtener automáticamente su número de serie sin transcribirlo manualmente.

**Criterios de aceptación:**
- [ ] Al subir una foto `.jpg`/`.png`/`.webp` válida, se muestra la vista previa de la imagen en pantalla.
- [ ] El sistema ejecuta el motor de extracción y presenta el valor detectado en un campo editable `SERIAL` junto con el nivel de confianza o método usado (código de barras / OCR / visión).
- [ ] Si la imagen no contiene un serial legible, el sistema notifica claramente el motivo y permite ingreso manual o recarga de otra foto sin bloquear la app.

### HU-02: Registro del serial en la siguiente fila libre del Excel
> **Como** operador,  
> **quiero** confirmar el serial identificado para que se guarde automáticamente en la columna `SERIAL` (`H`) del archivo en `Suministros_Vacios/`,  
> **para** mantener actualizado el reporte de recolección sin abrir Excel manualmente.

**Criterios de aceptación:**
- [ ] El sistema localiza la primera fila `r >= 9` en la hoja `SP` donde `H{r}` está vacía.
- [ ] Antes de escribir, crea un respaldo del archivo Excel original.
- [ ] Escribe el serial en `H{r}` (y los campos adicionales habilitados) sin alterar el contenido ni estilos de otras celdas.
- [ ] Si el serial ya existe en `H9:H{ultima}`, muestra una advertencia y solicita confirmación explícita antes de continuar.

### HU-03: Expansión automática de filas con formato preservado
> **Como** operador,  
> **quiero** que cuando se llenen las 8 filas iniciales (`9..16`) del formato, la app cree automáticamente nuevas filas copiando el diseño y datos base,  
> **para** registrar cualquier cantidad de suministros sin descuadrar el documento ni romper el total.

**Criterios de aceptación:**
- [ ] Cuando `H9:H16` estén ocupadas y se registre un 9.º suministro, se inserta una fila nueva en la posición `17` desplazando la fila de totales a la fila `18`.
- [ ] La nueva fila `17` conserva los mismos bordes, fuentes, alineación, formato de fecha y los valores base de `B:G` de la fila `16`.
- [ ] La fórmula de totales en `K18` se actualiza a `=SUM(K9:K17)` (y así sucesivamente para `N` filas).
- [ ] El título combinado `B6:K6`, el logo incrustado y la hoja `Hoja1` permanecen intactos.

---

## 5. Preguntas Abiertas Críticas (A confirmar con el usuario en Compuerta Humana 1)

1. **Motor de reconocimiento de imagen preferido:**
   - **Opción A (100% Local y gratuito):** Lectura de código de barras/QR (`zxing-cpp`/`pyzbar`) + preprocesamiento OpenCV + **Tesseract OCR v5.5** (ya instalado en el equipo). No requiere internet ni costos por API, pero puede tener menor precisión en fotos muy borrosas o con poco contraste.
   - **Opción B (Híbrido con IA de Visión):** Local primero + respaldo opcional con API de Visión (ej. Gemini / OpenAI) usando una API key en `.env` para máxima precisión en etiquetas complejas de tóner/fusor/unidad de imagen.
2. **Formato de salida del archivo Excel:**
   - ¿Es obligatorio conservar estrictamente la extensión legada **`.xls`** (requiere usar **Microsoft Excel COM** instalado en Windows para no perder el logo ni la tabla dinámica), o es aceptable guardar/trabajar en formato moderno **`.xlsx`**?
3. **Llenado de columnas complementarias (`I: TIPO DE PRODUCTO`, `J: PN`, `K: CANT`):**
   - ¿La app debe llenar únicamente `H` (`SERIAL`) o también debe permitir/completar `TIPO DE PRODUCTO` (ej. `Tóner`, `Unidad de Imagen`, `Fusor`), `PN` (Part Number si aparece en la etiqueta) y `CANT` (por defecto `1`)?
4. **Archivo destino en `Suministros_Vacios/`:**
   - ¿Siempre se trabajará sobre el archivo activo dentro de `Suministros_Vacios/` (permitiendo elegir si hay más de uno por fecha) y en qué formato de interfaz prefieres la app: **Web local (navegador)** o **Escritorio Windows**?
5. **Muestras reales de etiquetas:**
   - ¿Puedes compartir 2 o 3 fotos de ejemplo (tóner, unidad de imagen y fusor, ej. Lexmark según los PN detectados en `Hoja1`) para calibrar las reglas de extracción de `SERIAL` y `PN`?
