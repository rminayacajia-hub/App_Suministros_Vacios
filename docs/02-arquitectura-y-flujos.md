# 02 — Arquitectura Conceptual y Flujos de Proceso

**Proyecto:** App de Identificación de Seriales de Suministros Vacíos y Registro en Excel  
**Nota:** Este documento describe la arquitectura conceptual y los flujos de datos/proceso a nivel de análisis. La selección definitiva de stack, librerías y plan de implementación por fases corresponde a `@orquestador` sujeto a aprobación en Compuerta Humana 1.

---

## 1. Arquitectura Conceptual por Capas (SOLID — SRP)

Se propone una arquitectura desacoplada en 4 responsabilidades bien delimitadas:

1. **Capa de Presentación (UI Local):** Carga de fotografías, previsualización, edición/confirmación del serial y tabla en vivo del estado de la hoja `SP`.
2. **Servicio de Reconocimiento de Suministros (Estrategia intercambiable):** Pipeline de preprocesamiento de imagen -> decodificación de código de barras/DataMatrix/QR -> OCR local (Tesseract 5.5) y/o adaptador opcional de Visión IA -> parser heurístico de `SERIAL`, `TIPO DE PRODUCTO` y `PN`.
3. **Servicio de Gestión de Excel (Adaptador de persistencia):** Lectura del libro en `Suministros_Vacios/`, verificación de duplicados, generación de respaldo automático, localización de primera fila vacía en columna `H`, inserción de filas preservando estilos `B:K` + datos base `B:G` + desplazamiento y actualización de fórmula `=SUM(K9:K{N-1})`.
4. **Capa de Seguridad y Validación:** Validación de tipo/tamaño/*magic bytes* de imagen, sanitización de rutas dentro de `Suministros_Vacios/` y control de archivo bloqueado.

```mermaid
flowchart TD
    U["Usuario Operador"] --> UI["Interfaz Local (Carga de Foto y Validacion)"]
    UI --> VAL["Validador de Imagen (Tipo, Tamano, Magic Bytes)"]
    VAL --> PIPE["Pipeline de Extraccion de Serial"]
    PIPE --> BC["Lector de Codigo de Barras / QR"]
    PIPE --> OCR["OCR Local (Tesseract 5.5) / Vision IA Opcional"]
    BC --> PARSE["Parser de Etiqueta (SERIAL, Tipo, PN)"]
    OCR --> PARSE
    PARSE --> UI
    UI -->|"Confirmacion Humana"| SVC["Servicio de Registro Excel"]
    SVC --> DUP["Verificador de Seriales Duplicados"]
    SVC --> BKP["Gestor de Respaldo Automatico"]
    SVC --> XLS["Adaptador Excel (Hoja SP)"]
    XLS -->|"Fila libre en H9:H16"| WRITE["Escribir en H{fila} y campos opcionales"]
    XLS -->|"Sin filas libres"| GROW["Insertar fila antes de K{total}, copiar B:G y formato B:K, actualizar SUM"]
    GROW --> WRITE
    WRITE --> FILE[("Suministros_Vacios/*.xls")]
```

---

## 2. Flujo Secuencial: De la Foto al Registro en Excel

```mermaid
sequenceDiagram
    actor Op as Operador
    participant UI as Interfaz de Usuario
    participant Rec as Motor Reconocimiento
    participant Xls as Adaptador Excel
    participant FS as Carpeta Suministros_Vacios

    Op->>UI: Carga fotografia de suministro (Toner / Unidad Imagen / Fusor)
    UI->>Rec: Envia imagen validada
    Rec->>Rec: Preprocesa imagen, detecta barcode y aplica OCR/Vision
    Rec-->>UI: Retorna SERIAL candidato, tipo sugerido y confianza
    UI-->>Op: Muestra vista previa y formulario editable
    Op->>UI: Verifica o corrige SERIAL y pulsa Registrar
    UI->>Xls: Solicita registrar (archivo, serial, tipo, pn, cant)
    Xls->>FS: Lee hoja SP y verifica si SERIAL ya existe en columna H
    alt SERIAL duplicado
        Xls-->>UI: Alerta de duplicado
        UI-->>Op: Solicita confirmacion o cancelacion
    else SERIAL nuevo
        Xls->>FS: Crea copia de respaldo con timestamp
        Xls->>Xls: Busca primera fila libre >= 9 en columna H
        alt Todas las filas ocupadas
            Xls->>Xls: Inserta fila antes de fila Total (K17+)
            Xls->>Xls: Copia formato B:K y datos base B:G de fila anterior
            Xls->>Xls: Actualiza formula =SUM(K9:K{ultima})
        end
        Xls->>FS: Escribe SERIAL en H{fila} y guarda libro preservando formato
        Xls-->>UI: Confirmacion (fila escrita y tabla actualizada)
        UI-->>Op: Muestra exito y lista actualizada
    end
```

---

## 3. Modelo Conceptual de Datos (Hoja `SP` y Registro de Escaneo)

```mermaid
erDiagram
    ARCHIVO_EXCEL ||--|{ FILA_RECOLECCION : "contiene en hoja SP"
    ARCHIVO_EXCEL ||--o{ RESPALDO_EXCEL : "genera antes de guardar"
    FILA_RECOLECCION ||--o| ESCANEO_IMAGEN : "se alimenta de"

    ARCHIVO_EXCEL {
        string nombre_archivo "Ej. Suministros_Vacios_HVQ_ 24-11-2026.xls"
        string formato "BIFF8 (.xls) o OOXML (.xlsx)"
        string hoja_objetivo "SP"
        int fila_inicio_datos "9"
        int fila_total_actual "17 (dinamica al crecer)"
    }

    FILA_RECOLECCION {
        int numero_fila "9..N"
        date col_B_fecha "FECHA DE SOLICITUD DE RECOLECCION"
        string col_C_sp "SP (Sitio / Cliente)"
        string col_D_contacto "CONTACTO"
        string col_E_telefono "TELEFONO"
        string col_F_direccion "DIRECCION"
        string col_G_ciudad "CIUDAD"
        string col_H_serial "SERIAL (Campo objetivo principal)"
        string col_I_tipo_producto "TIPO DE PRODUCTO (Toner / Unidad Imagen / Fusor)"
        string col_J_pn "PN (Part Number)"
        int col_K_cant "CANT"
    }

    ESCANEO_IMAGEN {
        string nombre_imagen
        string metodo_extraccion "barcode | ocr | vision_ia | manual"
        string serial_detectado
        float confianza
        datetime fecha_escaneo
    }

    RESPALDO_EXCEL {
        string ruta_respaldo
        string sha256_origen
        datetime fecha_creacion
    }
```

---

## 4. Regla Exacta de Expansión de Filas en la Hoja `SP`

Basado en la estructura binaria verificada del archivo `Suministros_Vacios_HVQ_ 24-11-2026.xls`:

1. **Rango inicial de datos:** Filas `9` a `16` (8 filas con columnas `B:G` pre-llenadas y `H:K` vacías).
2. **Fila de totales inicial:** Fila `17` (`K17 = SUM(K9:K16)`).
3. **Condición de inserción:** Al solicitar registro cuando no existe ninguna fila `r` en `[9 .. fila_total - 1]` con `H{r}` vacía:
   - Insertar una nueva fila en `fila_nueva = fila_total` (empujando la fila de totales a `fila_total + 1`).
   - Clonar estilos (bordes, fuente, alineación, relleno, formato numérico/fecha) de `B{fila_nueva - 1}:K{fila_nueva - 1}` hacia `B{fila_nueva}:K{fila_nueva}` y preservar la altura de fila.
   - Copiar los valores fijos de recolección de `B{fila_nueva - 1}:G{fila_nueva - 1}` hacia `B{fila_nueva}:G{fila_nueva}`.
   - Escribir el nuevo `SERIAL` en `H{fila_nueva}` (y `I/J/K` si aplica).
   - Actualizar la fórmula de totales en `K{fila_total + 1}` a `=SUM(K9:K{fila_nueva})`.
