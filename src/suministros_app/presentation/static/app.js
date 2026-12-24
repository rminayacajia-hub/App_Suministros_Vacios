"use strict";

(() => {
  const CONCURRENCIA_ESCANEO = 3;
  const TIPOS_SUMINISTRO = ["Tóner", "Unidad de imagen", "Fusor"];

  const estado = {
    archivoExcel: "",
    archivoImagen: null,
    previewIndividualUrl: null,
    ultimaFilaEscrita: null,
    solicitudPendienteDuplicado: null,
    catalogoPn: new Map(),
    serialesEnSp: new Map(),
    lote: [],
    loteIdSeq: 1,
    escaneandoLote: false,
    visorIndice: -1,
  };

  const els = {
    datalistPn: document.getElementById("catalogo-pn-datalist"),
    selectorExcel: document.getElementById("selector-archivo-excel"),
    btnCrearHoy: document.getElementById("btn-crear-hoy"),
    btnRecargarArchivos: document.getElementById("btn-recargar-archivos"),
    kpiOcupadas: document.getElementById("kpi-ocupadas"),
    kpiLibres: document.getElementById("kpi-libres"),
    kpiFilaTotal: document.getElementById("kpi-fila-total"),
    kpiTotal: document.getElementById("kpi-total"),
    bannerEstado: document.getElementById("banner-estado"),
    zonaDrop: document.getElementById("zona-drop-imagen"),
    inputImagen: document.getElementById("input-imagen"),
    dropzonePlaceholder: document.getElementById("dropzone-placeholder"),
    previewImagen: document.getElementById("preview-imagen"),
    btnSeleccionarFoto: document.getElementById("btn-seleccionar-foto"),
    btnLimpiarFoto: document.getElementById("btn-limpiar-foto"),
    btnEscanear: document.getElementById("btn-escanear"),
    badgeMetodo: document.getElementById("badge-metodo"),
    badgeConfianza: document.getElementById("badge-confianza"),
    alertaExtraccion: document.getElementById("alerta-extraccion"),
    bloqueCandidatos: document.getElementById("bloque-candidatos"),
    listaCandidatos: document.getElementById("lista-candidatos"),
    formRegistro: document.getElementById("form-registro"),
    inputSerial: document.getElementById("input-serial"),
    selectTipo: document.getElementById("select-tipo-producto"),
    inputPn: document.getElementById("input-pn"),
    inputCantidad: document.getElementById("input-cantidad"),
    btnRegistrar: document.getElementById("btn-registrar"),
    panelLote: document.getElementById("panel-lote"),
    barraProgresoLote: document.getElementById("barra-progreso-lote"),
    textoProgresoLote: document.getElementById("texto-progreso-lote"),
    pctProgresoLote: document.getElementById("pct-progreso-lote"),
    rellenoProgresoLote: document.getElementById("relleno-progreso-lote"),
    selectLoteTipoMasivo: document.getElementById("select-lote-tipo-masivo"),
    inputLotePnMasivo: document.getElementById("input-lote-pn-masivo"),
    btnAplicarMasivo: document.getElementById("btn-aplicar-masivo"),
    chkOmitirDuplicados: document.getElementById("chk-omitir-duplicados"),
    btnLimpiarLote: document.getElementById("btn-limpiar-lote"),
    btnRegistrarLote: document.getElementById("btn-registrar-lote"),
    resumenLote: document.getElementById("resumen-lote"),
    tablaLoteBody: document.getElementById("tabla-lote-body"),
    subtituloTabla: document.getElementById("subtitulo-tabla"),
    badgeNuevaFila: document.getElementById("badge-nueva-fila"),
    btnLimpiarSp: document.getElementById("btn-limpiar-sp"),
    tablaBody: document.getElementById("tabla-sp-body"),
    modalDuplicado: document.getElementById("modal-duplicado"),
    modalDuplicadoMensaje: document.getElementById("modal-duplicado-mensaje"),
    btnCancelarDuplicado: document.getElementById("btn-cancelar-duplicado"),
    btnConfirmarDuplicado: document.getElementById("btn-confirmar-duplicado"),
    modalLimpiarSp: document.getElementById("modal-limpiar-sp"),
    modalLimpiarSpMensaje: document.getElementById("modal-limpiar-sp-mensaje"),
    btnCancelarLimpiarSp: document.getElementById("btn-cancelar-limpiar-sp"),
    btnConfirmarLimpiarSp: document.getElementById("btn-confirmar-limpiar-sp"),
    modalVisorFoto: document.getElementById("modal-visor-foto"),
    visorFotoTitulo: document.getElementById("visor-foto-titulo"),
    visorFotoImagen: document.getElementById("visor-foto-imagen"),
    visorFotoContador: document.getElementById("visor-foto-contador"),
    btnVisorAnterior: document.getElementById("btn-visor-anterior"),
    btnVisorSiguiente: document.getElementById("btn-visor-siguiente"),
    btnVisorCerrar: document.getElementById("btn-visor-cerrar"),
    btnSalirApp: document.getElementById("btn-salir-app"),
    modalSalirApp: document.getElementById("modal-salir-app"),
    btnCancelarSalirApp: document.getElementById("btn-cancelar-salir-app"),
    btnConfirmarSalirApp: document.getElementById("btn-confirmar-salir-app"),
  };

  function mostrarBanner(mensaje, tipo = "info") {
    els.bannerEstado.textContent = mensaje;
    els.bannerEstado.className = `banner banner-${tipo}`;
  }

  function ocultarBanner() {
    els.bannerEstado.className = "banner oculto";
    els.bannerEstado.textContent = "";
  }

  async function fetchJsonSeguro(url, opciones = undefined) {
    const resp = await fetch(url, opciones);
    const texto = await resp.text();
    let data = {};
    if (texto) {
      try {
        data = JSON.parse(texto);
      } catch {
        throw new Error(texto || "Error de comunicación con el servidor.");
      }
    }
    return { resp, data };
  }

  function inferirTipoPorPnLocal(pn) {
    if (!pn) return "";
    return estado.catalogoPn.get(pn.trim().toUpperCase()) || "";
  }

  function actualizarTarjetasKpiYTabla(data) {
    estado.serialesEnSp.clear();
    if (Array.isArray(data.filas)) {
      data.filas.forEach((fila) => {
        if (fila.serial && String(fila.serial).trim()) {
          estado.serialesEnSp.set(
            String(fila.serial).trim().toUpperCase(),
            fila.numero_fila
          );
        }
      });
    }
    els.kpiOcupadas.textContent = String(data.filas_ocupadas);
    els.kpiLibres.textContent = String(data.filas_libres);
    els.kpiFilaTotal.textContent = `Fila ${data.fila_total}`;
    els.kpiTotal.textContent = String(data.suma_total);
    els.subtituloTabla.textContent = `Archivo activo: ${data.archivo} · ${data.filas_ocupadas} ocupadas / ${data.filas_libres} libres.`;
    renderizarTablaSP(data.filas);
  }

  async function cargarCatalogoPn() {
    try {
      const { resp, data } = await fetchJsonSeguro("/api/v1/catalogo-pn");
      if (!resp.ok || !Array.isArray(data.items)) return;

      estado.catalogoPn.clear();
      els.datalistPn.replaceChildren();
      data.items.forEach((item) => {
        estado.catalogoPn.set(item.pn.toUpperCase(), item.tipo_producto);
        const opt = document.createElement("option");
        opt.value = item.pn;
        opt.label = `${item.pn} — ${item.tipo_producto}`;
        els.datalistPn.appendChild(opt);
      });
    } catch {
      // Catálogo opcional; la UI opera normalmente si no se carga.
    }
  }

  function poblarSelectorArchivos(archivos, archivoPreferido = "", archivoHoy = "") {
    els.selectorExcel.replaceChildren();
    if (!archivos || archivos.length === 0) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "No hay archivos .xls/.xlsx en Suministros_Vacios/";
      els.selectorExcel.appendChild(opt);
      estado.archivoExcel = "";
      renderizarTablaVacia("Usa 'Usar / Crear archivo de hoy' o agrega un Excel en Suministros_Vacios/.");
      return "";
    }

    archivos.forEach((nombre) => {
      const opt = document.createElement("option");
      opt.value = nombre;
      opt.textContent = nombre;
      els.selectorExcel.appendChild(opt);
    });

    const primerXlsx = archivos.find((n) => n.toLowerCase().endsWith(".xlsx"));
    const seleccionado =
      archivoPreferido && archivos.includes(archivoPreferido)
        ? archivoPreferido
        : archivos.includes(estado.archivoExcel)
          ? estado.archivoExcel
          : archivoHoy && archivos.includes(archivoHoy)
            ? archivoHoy
            : primerXlsx || archivos[0];
    els.selectorExcel.value = seleccionado;
    estado.archivoExcel = seleccionado;
    return seleccionado;
  }

  async function cargarArchivosExcel(archivoPreferido = "", mostrarConfirmacion = false) {
    els.selectorExcel.disabled = true;
    try {
      const { resp, data } = await fetchJsonSeguro("/api/v1/archivos");
      if (!resp.ok) {
        throw new Error(data.detalle || "No se pudo obtener la lista de archivos Excel.");
      }
      const seleccionado = poblarSelectorArchivos(
        data.archivos,
        archivoPreferido,
        data.archivo_hoy || ""
      );
      if (seleccionado) {
        const estadoSp = await cargarEstadoHojaSP(seleccionado);
        if (mostrarConfirmacion && estadoSp) {
          mostrarBanner(
            `Datos actualizados: ${estadoSp.filas_ocupadas} filas ocupadas, ` +
              `${estadoSp.filas_libres} libres (${estadoSp.archivo}).`,
            "info"
          );
        }
      } else if (mostrarConfirmacion) {
        mostrarBanner("Lista actualizada: no se encontraron archivos Excel.", "info");
      }
    } catch (err) {
      mostrarBanner(err.message, "error");
    } finally {
      els.selectorExcel.disabled = false;
    }
  }

  async function crearOUsarArchivoHoy() {
    els.btnCrearHoy.disabled = true;
    els.btnCrearHoy.textContent = "Preparando...";
    try {
      const { resp, data } = await fetchJsonSeguro("/api/v1/archivos/crear-hoy", {
        method: "POST",
      });
      if (!resp.ok) {
        throw new Error(data.detalle || "No se pudo crear el archivo diario de hoy.");
      }

      const seleccionado = poblarSelectorArchivos(data.archivos, data.archivo);
      if (seleccionado) {
        await cargarEstadoHojaSP(seleccionado);
      }
      mostrarBanner(
        data.creado
          ? `Archivo de hoy creado: ${data.archivo}`
          : `Usando archivo de hoy: ${data.archivo}`,
        "success"
      );
    } catch (err) {
      mostrarBanner(err.message, "error");
    } finally {
      els.btnCrearHoy.disabled = false;
      els.btnCrearHoy.textContent = "Usar / Crear archivo de hoy";
    }
  }

  async function cargarEstadoHojaSP(nombreArchivo) {
    if (!nombreArchivo) return null;
    els.subtituloTabla.textContent = `Leyendo hoja SP de ${nombreArchivo}...`;
    try {
      const { resp, data } = await fetchJsonSeguro(
        `/api/v1/registros?archivo=${encodeURIComponent(nombreArchivo)}`
      );
      if (!resp.ok) {
        throw new Error(data.detalle || "Error al leer la hoja SP del archivo Excel.");
      }

      actualizarTarjetasKpiYTabla(data);
      return data;
    } catch (err) {
      mostrarBanner(err.message, "error");
      renderizarTablaVacia(err.message);
      return null;
    }
  }

  function renderizarTablaVacia(mensaje) {
    els.tablaBody.replaceChildren();
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 8;
    td.className = "empty-cell";
    td.textContent = mensaje;
    tr.appendChild(td);
    els.tablaBody.appendChild(tr);
  }

  function renderizarTablaSP(filas) {
    els.tablaBody.replaceChildren();
    if (!filas || filas.length === 0) {
      renderizarTablaVacia("No se encontraron filas de recolección en la hoja SP.");
      return;
    }

    filas.forEach((fila) => {
      const tr = document.createElement("tr");
      const ocupada = Boolean(fila.serial);
      if (!ocupada) {
        tr.classList.add("fila-libre");
      }
      if (estado.ultimaFilaEscrita === fila.numero_fila) {
        tr.classList.add("fila-reciente");
      }

      const valores = [
        String(fila.numero_fila),
        fila.fecha || "—",
        fila.sp || "—",
        fila.serial || "—",
        fila.tipo_producto || "—",
        fila.pn || "—",
        fila.cantidad !== null && fila.cantidad !== undefined ? String(fila.cantidad) : "—",
      ];

      valores.forEach((texto, idx) => {
        const td = document.createElement("td");
        td.textContent = texto;
        if (idx === 6) {
          td.className = "text-right";
        }
        tr.appendChild(td);
      });

      const tdEstado = document.createElement("td");
      const span = document.createElement("span");
      span.className = `estado-tag ${ocupada ? "estado-ocupada" : "estado-libre"}`;
      span.textContent = ocupada ? "Ocupada" : "Disponible";
      tdEstado.appendChild(span);
      tr.appendChild(tdEstado);

      els.tablaBody.appendChild(tr);
    });
  }

  /* ==================== LIMPIEZA DE HOJA SP ==================== */

  function abrirModalLimpiarSp() {
    if (!estado.archivoExcel) {
      mostrarBanner("Selecciona primero un archivo Excel para limpiar su hoja SP.", "warning");
      return;
    }
    els.modalLimpiarSpMensaje.textContent =
      `¿Estás seguro de que deseas limpiar todos los registros de la hoja SP del archivo '${estado.archivoExcel}'?`;
    els.modalLimpiarSp.classList.remove("oculto");
  }

  async function confirmarLimpiarHojaSp() {
    els.modalLimpiarSp.classList.add("oculto");
    if (!estado.archivoExcel) return;

    els.btnLimpiarSp.disabled = true;
    els.btnLimpiarSp.textContent = "Limpiando...";
    els.badgeNuevaFila.classList.add("oculto");

    try {
      const { resp, data } = await fetchJsonSeguro("/api/v1/registros/limpiar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ archivo: estado.archivoExcel }),
      });

      if (resp.status === 423) {
        mostrarBanner(
          data.detalle || "El archivo está abierto en Excel. Ciérralo y vuelve a intentar.",
          "warning"
        );
        return;
      }

      if (!resp.ok) {
        throw new Error(data.detalle || "No se pudo limpiar la hoja SP.");
      }

      estado.ultimaFilaEscrita = null;
      if (data.estado) {
        actualizarTarjetasKpiYTabla(data.estado);
      }
      mostrarBanner(
        data.mensaje || `Hoja SP de '${estado.archivoExcel}' limpiada correctamente.`,
        "success"
      );
    } catch (err) {
      mostrarBanner(err.message, "error");
    } finally {
      els.btnLimpiarSp.disabled = false;
      els.btnLimpiarSp.textContent = "Limpiar hoja SP";
    }
  }

  /* ==================== CARGA INDIVIDUAL Y LIMPIEZA ==================== */

  function limpiarFormularioIndividual() {
    if (estado.previewIndividualUrl) {
      URL.revokeObjectURL(estado.previewIndividualUrl);
      estado.previewIndividualUrl = null;
    }
    estado.archivoImagen = null;
    els.inputImagen.value = "";
    els.previewImagen.removeAttribute("src");
    els.previewImagen.classList.add("oculto");
    els.dropzonePlaceholder.classList.remove("oculto");
    els.btnEscanear.disabled = true;
    els.btnLimpiarFoto.disabled = true;

    els.badgeMetodo.classList.add("oculto");
    els.badgeConfianza.classList.add("oculto");
    els.alertaExtraccion.classList.add("oculto");
    els.bloqueCandidatos.classList.add("oculto");
    els.listaCandidatos.replaceChildren();

    els.inputSerial.value = "";
    els.selectTipo.value = "";
    els.inputPn.value = "";
    els.inputCantidad.value = "1";
  }

  function manejarSeleccionArchivos(fileList) {
    const archivos = Array.from(fileList || []);
    if (archivos.length === 0) return;

    if (archivos.length === 1 && estado.lote.length === 0) {
      seleccionarImagenIndividual(archivos[0]);
      return;
    }

    agregarFotosAlLote(archivos);
  }

  function seleccionarImagenIndividual(archivo) {
    if (estado.previewIndividualUrl) {
      URL.revokeObjectURL(estado.previewIndividualUrl);
    }
    estado.archivoImagen = archivo;
    estado.previewIndividualUrl = URL.createObjectURL(archivo);
    els.btnEscanear.disabled = false;
    els.btnLimpiarFoto.disabled = false;

    els.previewImagen.src = estado.previewIndividualUrl;
    els.previewImagen.classList.remove("oculto");
    els.dropzonePlaceholder.classList.add("oculto");

    escanearImagenActual();
  }

  async function escanearImagenActual() {
    if (!estado.archivoImagen) return;

    ocultarBanner();
    els.btnEscanear.disabled = true;
    els.btnEscanear.textContent = "Analizando...";
    els.alertaExtraccion.classList.add("oculto");

    const formData = new FormData();
    formData.append("archivo", estado.archivoImagen);

    try {
      const { resp, data } = await fetchJsonSeguro("/api/v1/escanear", {
        method: "POST",
        body: formData,
      });
      if (!resp.ok) {
        throw new Error(data.detalle || "No se pudo analizar la imagen.");
      }

      mostrarResultadoExtraccion(data);
    } catch (err) {
      mostrarBanner(err.message, "error");
    } finally {
      els.btnEscanear.disabled = !estado.archivoImagen;
      els.btnEscanear.textContent = "Analizar etiqueta";
    }
  }

  function mostrarResultadoExtraccion(data) {
    const porcentaje = Math.round((data.confianza || 0) * 100);
    els.badgeMetodo.textContent = `Método: ${data.metodo}`;
    els.badgeMetodo.className = "pill pill-neutral";

    els.badgeConfianza.textContent = `Confianza: ${porcentaje}%`;
    els.badgeConfianza.className =
      porcentaje >= 70 ? "pill pill-success" : "pill pill-warning";

    if (data.advertencia) {
      els.alertaExtraccion.textContent = data.advertencia;
      els.alertaExtraccion.classList.remove("oculto");
    } else {
      els.alertaExtraccion.classList.add("oculto");
    }

    if (data.serial_principal) {
      els.inputSerial.value = data.serial_principal;
    }
    if (data.pn_sugerido) {
      els.inputPn.value = data.pn_sugerido;
    }
    if (data.tipo_sugerido) {
      els.selectTipo.value = data.tipo_sugerido;
    } else if (data.pn_sugerido) {
      const inferido = inferirTipoPorPnLocal(data.pn_sugerido);
      if (inferido) {
        els.selectTipo.value = inferido;
      }
    }

    els.listaCandidatos.replaceChildren();
    if (data.candidatos && data.candidatos.length > 0) {
      els.bloqueCandidatos.classList.remove("oculto");
      data.candidatos.forEach((cand) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "chip-candidato";
        if (cand.valor === data.serial_principal) {
          btn.classList.add("activo");
        }
        const pct = Math.round((cand.confianza || 0) * 100);
        btn.textContent = `${cand.valor} (${pct}%)`;
        btn.addEventListener("click", () => {
          els.inputSerial.value = cand.valor;
          els.listaCandidatos.querySelectorAll(".chip-candidato").forEach((c) => {
            c.classList.remove("activo");
          });
          btn.classList.add("activo");
        });
        els.listaCandidatos.appendChild(btn);
      });
    } else {
      els.bloqueCandidatos.classList.add("oculto");
    }
  }

  /* ==================== VISOR LIGHTBOX DE FOTOS DEL LOTE ==================== */

  function obtenerIndicesConFoto() {
    const indices = [];
    estado.lote.forEach((item, idx) => {
      if (item && item.previewUrl) {
        indices.push(idx);
      }
    });
    return indices;
  }

  function abrirVisorFoto(indice) {
    if (indice < 0 || indice >= estado.lote.length) return;
    if (!estado.lote[indice] || !estado.lote[indice].previewUrl) return;
    estado.visorIndice = indice;
    actualizarContenidoVisorFoto();
    els.modalVisorFoto.classList.remove("oculto");
  }

  function navegarVisorFoto(delta) {
    const indicesConFoto = obtenerIndicesConFoto();
    const posActual = indicesConFoto.indexOf(estado.visorIndice);
    if (posActual === -1) return;
    const nuevaPos = posActual + delta;
    if (nuevaPos >= 0 && nuevaPos < indicesConFoto.length) {
      estado.visorIndice = indicesConFoto[nuevaPos];
      actualizarContenidoVisorFoto();
    }
  }

  function actualizarContenidoVisorFoto() {
    const indicesConFoto = obtenerIndicesConFoto();
    const posFoto = indicesConFoto.indexOf(estado.visorIndice);
    if (indicesConFoto.length === 0 || posFoto === -1) {
      cerrarVisorFoto();
      return;
    }
    const item = estado.lote[estado.visorIndice];
    const serialTxt = item.serial ? ` · Serial: ${item.serial}` : " · Sin serial detectado";
    els.visorFotoTitulo.textContent = `#${estado.visorIndice + 1} — ${item.nombreArchivo}${serialTxt}`;
    els.visorFotoImagen.src = item.previewUrl;
    els.visorFotoImagen.alt = item.nombreArchivo;
    els.visorFotoContador.textContent = `Foto ${posFoto + 1} de ${indicesConFoto.length}`;
    els.btnVisorAnterior.disabled = posFoto <= 0;
    els.btnVisorSiguiente.disabled = posFoto >= indicesConFoto.length - 1;
  }

  function cerrarVisorFoto() {
    estado.visorIndice = -1;
    els.modalVisorFoto.classList.add("oculto");
    els.visorFotoImagen.removeAttribute("src");
  }

  /* ==================== COLA DE ESCANEO POR LOTE (50+ FOTOS) ==================== */

  function actualizarBotonRegistrarLote() {
    const listos = estado.lote.filter((it) => it.serial.trim().length > 0).length;
    els.btnRegistrarLote.textContent = `Registrar lote en Excel (${listos})`;
    els.btnRegistrarLote.disabled = estado.escaneandoLote || listos === 0;
  }

  function actualizarProgresoLote(completados, total) {
    if (total <= 0) {
      els.barraProgresoLote.classList.add("oculto");
      return;
    }
    const pct = Math.round((completados / total) * 100);
    els.barraProgresoLote.classList.remove("oculto");
    els.textoProgresoLote.textContent =
      completados < total
        ? `Escaneando ${completados} / ${total}...`
        : `Escaneo finalizado: ${total} / ${total} fotos procesadas.`;
    els.pctProgresoLote.textContent = `${pct}%`;
    els.rellenoProgresoLote.style.width = `${pct}%`;
  }

  async function agregarFotosAlLote(archivos) {
    ocultarBanner();
    els.resumenLote.classList.add("oculto");
    els.panelLote.classList.remove("oculto");

    const nuevosItems = archivos.map((file) => ({
      id: estado.loteIdSeq++,
      file,
      nombreArchivo: file.name,
      previewUrl: URL.createObjectURL(file),
      serial: "",
      tipoProducto: "",
      pn: "",
      cantidad: 1,
      estado: "escaneando",
      detalle: "En cola...",
    }));

    estado.lote.push(...nuevosItems);
    renderizarTablaLote();
    await procesarColaEscaneo(nuevosItems);
  }

  async function procesarColaEscaneo(itemsPendientes) {
    estado.escaneandoLote = true;
    actualizarBotonRegistrarLote();

    const total = itemsPendientes.length;
    let completados = 0;
    let puntero = 0;
    actualizarProgresoLote(0, total);

    async function worker() {
      while (puntero < itemsPendientes.length) {
        const indice = puntero++;
        const item = itemsPendientes[indice];
        if (!estado.lote.includes(item)) {
          completados++;
          actualizarProgresoLote(completados, total);
          continue;
        }

        const formData = new FormData();
        formData.append("archivo", item.file);

        try {
          const { resp, data } = await fetchJsonSeguro("/api/v1/escanear", {
            method: "POST",
            body: formData,
          });
          if (!resp.ok) {
            item.estado = "error";
            item.detalle = data.detalle || "Imagen inválida";
          } else {
            item.serial = data.serial_principal || "";
            item.pn = data.pn_sugerido || "";
            item.tipoProducto =
              data.tipo_sugerido || inferirTipoPorPnLocal(item.pn) || "";
            item.cantidad = 1;
            if (!item.serial || (data.confianza || 0) < 0.7) {
              item.estado = "revisar";
              item.detalle = item.serial
                ? `Confianza ${Math.round((data.confianza || 0) * 100)}%`
                : "Sin serial detectado";
            } else {
              item.estado = "listo";
              item.detalle = `${Math.round((data.confianza || 0) * 100)}% (${data.metodo})`;
            }
          }
        } catch (err) {
          item.estado = "error";
          item.detalle = err.message;
        }

        completados++;
        actualizarProgresoLote(completados, total);
        renderizarTablaLote();
      }
    }

    const workers = Array.from(
      { length: Math.min(CONCURRENCIA_ESCANEO, itemsPendientes.length) },
      () => worker()
    );
    await Promise.all(workers);

    estado.escaneandoLote = false;
    marcarDuplicadosInternosLote();
    renderizarTablaLote();
    actualizarBotonRegistrarLote();
  }

  function marcarDuplicadosInternosLote() {
    const vistos = new Set();
    estado.lote.forEach((item) => {
      const s = item.serial.trim().toUpperCase();
      if (!s) return;
      if (vistos.has(s) && item.estado === "listo") {
        item.estado = "duplicado";
        item.detalle = "Duplicado dentro del lote";
      } else {
        vistos.add(s);
      }
    });
  }

  function crearBadgeEstadoLote(item) {
    const span = document.createElement("span");
    const mapa = {
      escaneando: ["estado-escaneando", "Escaneando"],
      listo: ["estado-listo", "Listo"],
      revisar: ["estado-revisar", "Revisar"],
      duplicado: ["estado-duplicado", "Duplicado"],
      registrado: ["estado-registrado", "Registrado"],
      error: ["estado-error", "Error"],
    };
    const [clase, etiqueta] = mapa[item.estado] || ["estado-revisar", item.estado];
    span.className = `estado-tag ${clase}`;
    span.textContent = etiqueta;
    if (item.detalle) {
      span.title = item.detalle;
    }
    return span;
  }

  function renderizarTablaLote() {
    els.tablaLoteBody.replaceChildren();
    if (estado.lote.length === 0) {
      els.panelLote.classList.add("oculto");
      cerrarVisorFoto();
      actualizarBotonRegistrarLote();
      return;
    }

    estado.lote.forEach((item, idx) => {
      const tr = document.createElement("tr");

      // #
      const tdNum = document.createElement("td");
      tdNum.textContent = String(idx + 1);
      tr.appendChild(tdNum);

      // Miniatura foto clicable (abre Lightbox) o insignia Pistola si no tiene foto
      const tdFoto = document.createElement("td");
      if (item.previewUrl) {
        const img = document.createElement("img");
        img.src = item.previewUrl;
        img.alt = item.nombreArchivo;
        img.title = "Clic para ampliar foto";
        img.className = "thumb-lote";
        img.setAttribute("role", "button");
        img.tabIndex = 0;
        img.addEventListener("click", () => abrirVisorFoto(idx));
        img.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            abrirVisorFoto(idx);
          }
        });
        tdFoto.appendChild(img);
      } else {
        const insignia = document.createElement("span");
        insignia.className = "badge-origen-pistola";
        insignia.setAttribute("data-testid", "badge-origen-pistola");
        insignia.textContent = "Pistola";
        insignia.title = "Capturado con pistola lectora de código de barras (HID)";
        tdFoto.appendChild(insignia);
      }
      tr.appendChild(tdFoto);

      // SERIAL editable
      const tdSerial = document.createElement("td");
      const inpSerial = document.createElement("input");
      inpSerial.type = "text";
      inpSerial.className = "lote-input-serial";
      inpSerial.maxLength = 64;
      inpSerial.value = item.serial;
      inpSerial.placeholder = "Ingresar serial";
      inpSerial.addEventListener("input", () => {
        item.serial = inpSerial.value.trim();
        if (item.serial && item.estado === "revisar") {
          item.estado = "listo";
        }
        actualizarBotonRegistrarLote();
      });
      tdSerial.appendChild(inpSerial);
      tr.appendChild(tdSerial);

      // TIPO DE PRODUCTO editable
      const tdTipo = document.createElement("td");
      const selTipo = document.createElement("select");
      selTipo.className = "lote-select-tipo";
      const optVacio = document.createElement("option");
      optVacio.value = "";
      optVacio.textContent = "(Sin especificar)";
      selTipo.appendChild(optVacio);
      TIPOS_SUMINISTRO.forEach((tipo) => {
        const opt = document.createElement("option");
        opt.value = tipo;
        opt.textContent = tipo;
        selTipo.appendChild(opt);
      });
      selTipo.value = item.tipoProducto;
      selTipo.addEventListener("change", () => {
        item.tipoProducto = selTipo.value;
      });
      tdTipo.appendChild(selTipo);
      tr.appendChild(tdTipo);

      // PN editable con datalist + autocompletado de tipo
      const tdPn = document.createElement("td");
      const inpPn = document.createElement("input");
      inpPn.type = "text";
      inpPn.className = "lote-input-pn";
      inpPn.setAttribute("list", "catalogo-pn-datalist");
      inpPn.maxLength = 40;
      inpPn.value = item.pn;
      inpPn.placeholder = "Ej. 56F4U00";
      const sincronizarPnFila = () => {
        item.pn = inpPn.value.trim().toUpperCase();
        const tipoInferido = inferirTipoPorPnLocal(item.pn);
        if (tipoInferido) {
          item.tipoProducto = tipoInferido;
          selTipo.value = tipoInferido;
        }
      };
      inpPn.addEventListener("input", sincronizarPnFila);
      inpPn.addEventListener("change", sincronizarPnFila);
      tdPn.appendChild(inpPn);
      tr.appendChild(tdPn);

      // CANT (default 1)
      const tdCant = document.createElement("td");
      const inpCant = document.createElement("input");
      inpCant.type = "number";
      inpCant.className = "lote-input-cant";
      inpCant.min = "1";
      inpCant.max = "999";
      inpCant.value = String(item.cantidad || 1);
      inpCant.addEventListener("change", () => {
        item.cantidad = Math.max(1, Number.parseInt(inpCant.value, 10) || 1);
        inpCant.value = String(item.cantidad);
      });
      tdCant.appendChild(inpCant);
      tr.appendChild(tdCant);

      // Estado
      const tdEstado = document.createElement("td");
      tdEstado.appendChild(crearBadgeEstadoLote(item));
      tr.appendChild(tdEstado);

      // Acción eliminar
      const tdAccion = document.createElement("td");
      const btnEliminar = document.createElement("button");
      btnEliminar.type = "button";
      btnEliminar.className = "btn btn-danger-ghost";
      btnEliminar.textContent = "Quitar";
      btnEliminar.addEventListener("click", () => {
        if (item.previewUrl) {
          URL.revokeObjectURL(item.previewUrl);
        }
        estado.lote = estado.lote.filter((x) => x.id !== item.id);
        renderizarTablaLote();
      });
      tdAccion.appendChild(btnEliminar);
      tr.appendChild(tdAccion);

      els.tablaLoteBody.appendChild(tr);
    });

    actualizarBotonRegistrarLote();
  }

  function aplicarValoresMasivosAlLote() {
    const tipoMasivo = els.selectLoteTipoMasivo.value;
    const pnMasivo = els.inputLotePnMasivo.value.trim().toUpperCase();
    const tipoInferidoPn = pnMasivo ? inferirTipoPorPnLocal(pnMasivo) : "";

    if (!tipoMasivo && !pnMasivo) {
      mostrarBanner("Selecciona un tipo de producto o ingresa un PN para aplicar al lote.", "warning");
      return;
    }

    estado.lote.forEach((item) => {
      if (pnMasivo) {
        item.pn = pnMasivo;
      }
      if (tipoMasivo) {
        item.tipoProducto = tipoMasivo;
      } else if (tipoInferidoPn) {
        item.tipoProducto = tipoInferidoPn;
      }
    });

    renderizarTablaLote();
    mostrarBanner(`Valores masivos aplicados a ${estado.lote.length} ítems del lote.`, "info");
  }

  function limpiarLote() {
    estado.lote.forEach((item) => {
      if (item.previewUrl) {
        URL.revokeObjectURL(item.previewUrl);
      }
    });
    estado.lote = [];
    els.resumenLote.classList.add("oculto");
    els.barraProgresoLote.classList.add("oculto");
    renderizarTablaLote();
  }

  function agregarItemDesdePistola({ serial, tipoProducto, pn, cantidad, detalle }) {
    els.resumenLote.classList.add("oculto");
    els.panelLote.classList.remove("oculto");

    estado.lote.push({
      id: estado.loteIdSeq++,
      origen: "pistola",
      file: null,
      nombreArchivo: "Pistola HID",
      previewUrl: null,
      serial,
      tipoProducto: tipoProducto || "",
      pn: pn || "",
      cantidad: Math.max(1, Number.parseInt(cantidad, 10) || 1),
      estado: "listo",
      detalle: detalle || "Pistola HID",
    });

    renderizarTablaLote();
  }

  async function registrarLoteEnExcel() {
    if (!estado.archivoExcel) {
      mostrarBanner("Selecciona o crea primero el archivo Excel de hoy.", "warning");
      return;
    }

    const itemsConSerial = estado.lote.filter((it) => it.serial.trim().length > 0);
    if (itemsConSerial.length === 0) {
      mostrarBanner("No hay ítems con SERIAL válido en el lote para registrar.", "warning");
      return;
    }

    els.btnRegistrarLote.disabled = true;
    els.btnRegistrarLote.textContent = "Registrando lote...";
    els.badgeNuevaFila.classList.add("oculto");

    const payload = {
      archivo: estado.archivoExcel,
      permitir_duplicados: !els.chkOmitirDuplicados.checked,
      registros: itemsConSerial.map((it) => ({
        serial: it.serial.trim(),
        tipo_producto: it.tipoProducto || null,
        pn: it.pn.trim() || null,
        cantidad: Number.parseInt(it.cantidad, 10) || 1,
        permitir_duplicado: false,
      })),
    };

    try {
      const { resp, data } = await fetchJsonSeguro("/api/v1/registrar-lote", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (resp.status === 423) {
        mostrarBanner(
          data.detalle || "El archivo está abierto en Excel. Ciérralo y vuelve a intentar.",
          "warning"
        );
        return;
      }

      if (!resp.ok) {
        throw new Error(data.detalle || "No se pudo registrar el lote en Excel.");
      }

      if (Array.isArray(data.items)) {
        data.items.forEach((resItem) => {
          const objetivo = itemsConSerial[resItem.indice];
          if (!objetivo) return;
          objetivo.estado = resItem.estado;
          objetivo.detalle = resItem.mensaje || resItem.estado;
        });
      }

      if (data.filas_nuevas_creadas > 0) {
        els.badgeNuevaFila.classList.remove("oculto");
      }

      const textoResumen =
        `Lote completado en ${data.archivo}: ${data.total_registrados} registrados, ` +
        `${data.total_duplicados} duplicados omitidos, ${data.total_errores} con error ` +
        `y ${data.filas_nuevas_creadas} filas nuevas agregadas.`;

      els.resumenLote.textContent = textoResumen;
      els.resumenLote.classList.remove("oculto");
      mostrarBanner(textoResumen, "success");

      renderizarTablaLote();
      await cargarEstadoHojaSP(estado.archivoExcel);
    } catch (err) {
      mostrarBanner(err.message, "error");
    } finally {
      actualizarBotonRegistrarLote();
    }
  }

  /* ==================== REGISTRO INDIVIDUAL ==================== */

  async function enviarRegistro(permitirDuplicado = false) {
    if (!estado.archivoExcel) {
      mostrarBanner("Selecciona primero un archivo Excel válido.", "warning");
      return;
    }

    const serial = els.inputSerial.value.trim();
    if (!serial) {
      mostrarBanner("Ingresa o escanea el número de serie (SERIAL) antes de registrar.", "warning");
      els.inputSerial.focus();
      return;
    }

    const payload = {
      archivo: estado.archivoExcel,
      serial,
      tipo_producto: els.selectTipo.value || null,
      pn: els.inputPn.value.trim() || null,
      cantidad: Number.parseInt(els.inputCantidad.value, 10) || 1,
      permitir_duplicado: permitirDuplicado,
    };

    els.btnRegistrar.disabled = true;
    els.btnRegistrar.textContent = "Guardando...";
    els.badgeNuevaFila.classList.add("oculto");

    try {
      const { resp, data } = await fetchJsonSeguro("/api/v1/registrar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (resp.status === 409) {
        estado.solicitudPendienteDuplicado = payload;
        els.modalDuplicadoMensaje.textContent =
          data.detalle || `El serial ${serial} ya existe en la hoja SP.`;
        els.modalDuplicado.classList.remove("oculto");
        return;
      }

      if (resp.status === 423) {
        mostrarBanner(
          data.detalle || "El archivo está abierto en Excel. Ciérralo y vuelve a intentar.",
          "warning"
        );
        return;
      }

      if (!resp.ok) {
        throw new Error(data.detalle || "No se pudo registrar el suministro en Excel.");
      }

      estado.ultimaFilaEscrita = data.fila_escrita;
      const avisoFila = data.fila_creada
        ? ` Se insertó automáticamente la nueva fila ${data.fila_escrita} y se actualizó el total en fila ${data.fila_total}.`
        : ` Registrado en la fila ${data.fila_escrita}.`;

      if (data.fila_creada) {
        els.badgeNuevaFila.classList.remove("oculto");
      }

      // Limpieza automática del formulario, foto y candidatos manteniendo el banner de éxito.
      limpiarFormularioIndividual();
      mostrarBanner(
        `Serial ${data.serial} guardado correctamente en ${data.archivo}.${avisoFila}`,
        "success"
      );

      await cargarEstadoHojaSP(estado.archivoExcel);
    } catch (err) {
      mostrarBanner(err.message, "error");
    } finally {
      els.btnRegistrar.disabled = false;
      els.btnRegistrar.textContent = "Registrar en Excel";
    }
  }

  // Eventos de UI
  els.selectorExcel.addEventListener("change", (ev) => {
    estado.archivoExcel = ev.target.value;
    estado.ultimaFilaEscrita = null;
    els.badgeNuevaFila.classList.add("oculto");
    cargarEstadoHojaSP(estado.archivoExcel);
  });

  els.btnCrearHoy.addEventListener("click", () => {
    ocultarBanner();
    crearOUsarArchivoHoy();
  });

  els.btnRecargarArchivos.addEventListener("click", () => {
    cargarArchivosExcel("", true);
  });

  els.btnLimpiarSp.addEventListener("click", () => abrirModalLimpiarSp());
  els.btnCancelarLimpiarSp.addEventListener("click", () => {
    els.modalLimpiarSp.classList.add("oculto");
  });
  els.btnConfirmarLimpiarSp.addEventListener("click", () => confirmarLimpiarHojaSp());

  const sincronizarTipoIndividual = () => {
    const tipo = inferirTipoPorPnLocal(els.inputPn.value);
    if (tipo) {
      els.selectTipo.value = tipo;
    }
  };
  els.inputPn.addEventListener("input", sincronizarTipoIndividual);
  els.inputPn.addEventListener("change", sincronizarTipoIndividual);

  const sincronizarTipoMasivo = () => {
    const tipo = inferirTipoPorPnLocal(els.inputLotePnMasivo.value);
    if (tipo) {
      els.selectLoteTipoMasivo.value = tipo;
    }
  };
  els.inputLotePnMasivo.addEventListener("input", sincronizarTipoMasivo);
  els.inputLotePnMasivo.addEventListener("change", sincronizarTipoMasivo);

  els.btnSeleccionarFoto.addEventListener("click", () => els.inputImagen.click());
  els.btnLimpiarFoto.addEventListener("click", () => {
    limpiarFormularioIndividual();
    mostrarBanner("Foto y formulario individual limpiados.", "info");
  });
  els.zonaDrop.addEventListener("click", () => els.inputImagen.click());
  els.zonaDrop.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" || ev.key === " ") {
      ev.preventDefault();
      els.inputImagen.click();
    }
  });

  els.inputImagen.addEventListener("change", (ev) => {
    if (ev.target.files && ev.target.files.length > 0) {
      manejarSeleccionArchivos(ev.target.files);
      ev.target.value = "";
    }
  });

  ["dragenter", "dragover"].forEach((tipoEvento) => {
    els.zonaDrop.addEventListener(tipoEvento, (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      els.zonaDrop.classList.add("dragover");
    });
  });

  ["dragleave", "drop"].forEach((tipoEvento) => {
    els.zonaDrop.addEventListener(tipoEvento, (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      els.zonaDrop.classList.remove("dragover");
    });
  });

  els.zonaDrop.addEventListener("drop", (ev) => {
    const archivos = ev.dataTransfer && ev.dataTransfer.files;
    if (archivos && archivos.length > 0) {
      manejarSeleccionArchivos(archivos);
    }
  });

  els.btnEscanear.addEventListener("click", () => escanearImagenActual());
  els.btnAplicarMasivo.addEventListener("click", () => aplicarValoresMasivosAlLote());
  els.btnLimpiarLote.addEventListener("click", () => limpiarLote());
  els.btnRegistrarLote.addEventListener("click", () => registrarLoteEnExcel());

  els.formRegistro.addEventListener("submit", (ev) => {
    ev.preventDefault();
    enviarRegistro(false);
  });

  els.btnCancelarDuplicado.addEventListener("click", () => {
    estado.solicitudPendienteDuplicado = null;
    els.modalDuplicado.classList.add("oculto");
  });

  els.btnConfirmarDuplicado.addEventListener("click", () => {
    els.modalDuplicado.classList.add("oculto");
    enviarRegistro(true);
  });

  // Eventos del visor Lightbox
  els.btnVisorCerrar.addEventListener("click", () => cerrarVisorFoto());
  els.btnVisorAnterior.addEventListener("click", () => navegarVisorFoto(-1));
  els.btnVisorSiguiente.addEventListener("click", () => navegarVisorFoto(1));
  els.modalVisorFoto.addEventListener("click", (ev) => {
    if (ev.target === els.modalVisorFoto) {
      cerrarVisorFoto();
    }
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      if (!els.modalVisorFoto.classList.contains("oculto")) {
        cerrarVisorFoto();
      } else if (els.modalSalirApp && !els.modalSalirApp.classList.contains("oculto")) {
        els.modalSalirApp.classList.add("oculto");
      } else if (!els.modalLimpiarSp.classList.contains("oculto")) {
        els.modalLimpiarSp.classList.add("oculto");
      } else if (!els.modalDuplicado.classList.contains("oculto")) {
        els.modalDuplicado.classList.add("oculto");
      }
    } else if (!els.modalVisorFoto.classList.contains("oculto")) {
      if (ev.key === "ArrowLeft") {
        navegarVisorFoto(-1);
      } else if (ev.key === "ArrowRight") {
        navegarVisorFoto(1);
      }
    }
  });

  // Puente limpio para el módulo de pistola lectora HID (SRP)
  const appBridge = {
    obtenerArchivoExcel: () => estado.archivoExcel,
    inferirTipoPorPn: (pn) => inferirTipoPorPnLocal(pn),
    existeSerialEnCola: (serial) => {
      const clave = String(serial || "").trim().toUpperCase();
      return estado.lote.some((it) => it.serial.trim().toUpperCase() === clave);
    },
    obtenerFilaSerialEnSp: (serial) => {
      const clave = String(serial || "").trim().toUpperCase();
      return estado.serialesEnSp.has(clave) ? estado.serialesEnSp.get(clave) : null;
    },
    agregarItemDesdePistola,
    registrarEnSpLocal: (serial, fila) => {
      const clave = String(serial || "").trim().toUpperCase();
      if (clave) {
        estado.serialesEnSp.set(clave, fila);
      }
    },
    recargarHojaSp: async (ultimaFilaEscrita, filaCreada) => {
      estado.ultimaFilaEscrita = ultimaFilaEscrita;
      if (filaCreada) {
        els.badgeNuevaFila.classList.remove("oculto");
      }
      if (estado.archivoExcel) {
        await cargarEstadoHojaSP(estado.archivoExcel);
      }
    },
    mostrarBanner,
    fetchJsonSeguro,
    hayModalAbierto: () =>
      !els.modalDuplicado.classList.contains("oculto") ||
      !els.modalLimpiarSp.classList.contains("oculto") ||
      !els.modalVisorFoto.classList.contains("oculto") ||
      Boolean(els.modalSalirApp && !els.modalSalirApp.classList.contains("oculto")),
  };

  // --- Ciclo de vida local (Heartbeat + sendBeacon + Botón Salir) ---
  const INTERVALO_HEARTBEAT_MS = 5000;
  const CLAVE_CLIENT_ID = "suministros_client_id";
  let temporizadorHeartbeat = null;
  let cierreNotificado = false;
  let aplicacionCerrada = false;

  function obtenerTokenSesionLocal() {
    const meta = document.querySelector('meta[name="app-session-token"]');
    return meta ? (meta.getAttribute("content") || "").trim() : "";
  }

  function obtenerClientIdPestana() {
    try {
      const guardado = sessionStorage.getItem(CLAVE_CLIENT_ID);
      if (guardado && /^[A-Za-z0-9_-]{4,64}$/.test(guardado)) {
        return guardado;
      }
    } catch {
      // sessionStorage no disponible; se genera en memoria
    }

    let nuevoId = "";
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      nuevoId = window.crypto.randomUUID();
    } else {
      nuevoId = `tab_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
    }

    try {
      sessionStorage.setItem(CLAVE_CLIENT_ID, nuevoId);
    } catch {
      // Ignorar si el navegador restringe sessionStorage
    }
    return nuevoId;
  }

  const tokenSesionLocal = obtenerTokenSesionLocal();
  const clientIdPestana = obtenerClientIdPestana();

  function enviarHeartbeatLocal() {
    if (aplicacionCerrada || !tokenSesionLocal) {
      return;
    }
    fetch("/api/v1/sistema/heartbeat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ client_id: clientIdPestana, token: tokenSesionLocal }),
      keepalive: false,
    }).catch(() => {
      // Silencioso ante cortes transitorios
    });
  }

  function notificarCierrePestana() {
    if (cierreNotificado || aplicacionCerrada || !tokenSesionLocal) {
      return;
    }
    cierreNotificado = true;
    const payload = JSON.stringify({ client_id: clientIdPestana, token: tokenSesionLocal });
    if (navigator.sendBeacon) {
      const blob = new Blob([payload], { type: "text/plain;charset=UTF-8" });
      navigator.sendBeacon("/api/v1/sistema/cerrando", blob);
    } else {
      fetch("/api/v1/sistema/cerrando", {
        method: "POST",
        headers: { "Content-Type": "text/plain;charset=UTF-8" },
        body: payload,
        keepalive: true,
      }).catch(() => {});
    }
  }

  async function confirmarSalidaAplicacion() {
    if (aplicacionCerrada) {
      return;
    }
    aplicacionCerrada = true;
    cierreNotificado = true;

    if (temporizadorHeartbeat !== null) {
      clearInterval(temporizadorHeartbeat);
      temporizadorHeartbeat = null;
    }

    if (els.modalSalirApp) {
      els.modalSalirApp.classList.add("oculto");
    }
    if (els.btnSalirApp) {
      els.btnSalirApp.disabled = true;
    }

    try {
      await fetch("/api/v1/sistema/salir", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ client_id: clientIdPestana, token: tokenSesionLocal }),
      });
    } catch {
      // Si el servidor cerró inmediatamente la conexión, el objetivo ya se cumplió
    }

    mostrarBanner(
      "Aplicación cerrada correctamente. Ya puedes cerrar esta pestaña.",
      "success"
    );
    window.close();
  }

  if (els.btnSalirApp && els.modalSalirApp) {
    els.btnSalirApp.addEventListener("click", () => {
      els.modalSalirApp.classList.remove("oculto");
    });
  }
  if (els.btnCancelarSalirApp && els.modalSalirApp) {
    els.btnCancelarSalirApp.addEventListener("click", () => {
      els.modalSalirApp.classList.add("oculto");
    });
  }
  if (els.btnConfirmarSalirApp) {
    els.btnConfirmarSalirApp.addEventListener("click", () => {
      confirmarSalidaAplicacion();
    });
  }

  if (tokenSesionLocal) {
    enviarHeartbeatLocal();
    temporizadorHeartbeat = window.setInterval(enviarHeartbeatLocal, INTERVALO_HEARTBEAT_MS);
    window.addEventListener("pagehide", notificarCierrePestana);
    window.addEventListener("beforeunload", notificarCierrePestana);
  }

  window.SuministrosAppBridge = appBridge;
  if (window.LectorHidModule && typeof window.LectorHidModule.inicializar === "function") {
    window.LectorHidModule.inicializar(appBridge);
  }

  // Inicialización
  cargarCatalogoPn();
  cargarArchivosExcel();
})();
