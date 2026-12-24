"use strict";

(() => {
  const PATRON_BARCODE_DI_LEXMARK = /^S(CA[A-Z0-9]{8,14})$/;
  const PATRON_IDENTIFICADOR_SEGURO = /^[A-Z0-9\-_/.]+$/;
  const PREFIJOS_PELIGROSOS = ["=", "+", "-", "@", "\t", "\r", "\n", "\uff1d", "\uff0b", "\uff0d", "\uff20"];
  const RE_PREFIJO_SERIAL_ANSI = /^\(S\)\s*(.+)$/i;
  const RE_PREFIJO_SERIAL_EXPLICITO = /^(S\s*\/\s*N|SN|SERIAL)\s*[:#]\s*(.+)$/i;
  const RE_PREFIJO_PN_1P_PAREN = /^\(1P\)\s*(.+)$/i;
  const RE_PREFIJO_PN_P_PAREN = /^\(P\)\s*(.+)$/i;
  const RE_PREFIJO_PN_EXPLICITO = /^(P\s*\/\s*N|PN)\s*[:#]\s*(.+)$/i;
  const RE_PREFIJO_PN_DI_1P = /^1P([A-Z0-9][A-Z0-9\-_/.]{3,39})$/i;

  /* ==================== SINTETIZADOR WEB AUDIO API (100% OFFLINE) ==================== */

  function crearSintetizadorAudio() {
    let audioCtx = null;

    function obtenerContexto() {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      if (!audioCtx) {
        audioCtx = new Ctx();
      }
      if (audioCtx.state === "suspended") {
        audioCtx.resume().catch(() => {});
      }
      return audioCtx;
    }

    function tocarTono(ctx, frecuencia, duracionSeg, inicioOffset, tipoOnda, gananciaMax) {
      const ahora = ctx.currentTime + inicioOffset;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = tipoOnda;
      osc.frequency.setValueAtTime(frecuencia, ahora);

      gain.gain.setValueAtTime(0.0001, ahora);
      gain.gain.exponentialRampToValueAtTime(gananciaMax, ahora + 0.01);
      gain.gain.exponentialRampToValueAtTime(0.0001, ahora + duracionSeg);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start(ahora);
      osc.stop(ahora + duracionSeg + 0.01);
    }

    function reproducirBeep(tipo) {
      try {
        const ctx = obtenerContexto();
        if (!ctx) return;
        if (tipo === "ok") {
          tocarTono(ctx, 880, 0.085, 0, "sine", 0.14);
        } else if (tipo === "duplicado") {
          tocarTono(ctx, 330, 0.09, 0, "triangle", 0.16);
          tocarTono(ctx, 330, 0.09, 0.14, "triangle", 0.16);
        } else {
          tocarTono(ctx, 190, 0.22, 0, "sawtooth", 0.12);
        }
      } catch {
        // Degradación silenciosa si el navegador restringe o no soporta Web Audio API.
      }
    }

    return { reproducirBeep };
  }

  /* ==================== NORMALIZADOR LOCAL HID (< 10 ms) ==================== */

  function iniciaConPrefijoPeligroso(cadena) {
    if (!cadena) return false;
    return PREFIJOS_PELIGROSOS.some((pref) => cadena.startsWith(pref));
  }

  function limpiarTransporteYValidarFormula(crudo, campo) {
    if (typeof crudo !== "string") {
      return { ok: false, motivo: `La lectura de '${campo}' es obligatoria.` };
    }

    const recortado = crudo.replace(/^[ \r\n\t]+|[ \r\n\t]+$/g, "");
    if (/[\r\n\t]/.test(recortado)) {
      return {
        ok: false,
        motivo: `Lectura bloqueada: contiene separadores de control internos no permitidos (${campo}).`,
      };
    }

    if (iniciaConPrefijoPeligroso(recortado)) {
      return {
        ok: false,
        motivo: `Lectura bloqueada por seguridad OWASP (prefijo de fórmula en ${campo}).`,
      };
    }

    let sinControl = "";
    for (let i = 0; i < recortado.length; i++) {
      const code = recortado.charCodeAt(i);
      if (code >= 0x20 && code !== 0x7f) {
        sinControl += recortado[i];
      }
    }
    sinControl = sinControl.trim();

    if (iniciaConPrefijoPeligroso(sinControl)) {
      return {
        ok: false,
        motivo: `Lectura bloqueada por seguridad OWASP (prefijo de fórmula en ${campo}).`,
      };
    }

    return { ok: true, valor: sinControl };
  }

  function normalizarLecturaHidLocal(crudo, modoEsperado = "serial") {
    const modo = (modoEsperado || "serial").toLowerCase();
    const campo = modo === "pn" ? "pn" : "serial";
    const base = limpiarTransporteYValidarFormula(crudo, campo);
    if (!base.ok) return base;

    const limpio = base.valor;
    if (!limpio) {
      return { ok: false, motivo: "La lectura está vacía." };
    }

    if (modo === "pn") {
      let prefijoLimpiado = null;
      let candidato = limpio;

      let match = RE_PREFIJO_PN_1P_PAREN.exec(candidato);
      if (match) {
        prefijoLimpiado = "(1P)";
        candidato = match[1].trim();
      } else if ((match = RE_PREFIJO_PN_P_PAREN.exec(candidato))) {
        prefijoLimpiado = "(P)";
        candidato = match[1].trim();
      } else if ((match = RE_PREFIJO_PN_EXPLICITO.exec(candidato))) {
        prefijoLimpiado = `${match[1].toUpperCase().replace(/\s+/g, "")}:`;
        candidato = match[2].trim();
      } else if ((match = RE_PREFIJO_PN_DI_1P.exec(candidato))) {
        prefijoLimpiado = "1P";
        candidato = match[1].trim();
      }

      if (iniciaConPrefijoPeligroso(candidato)) {
        return {
          ok: false,
          motivo: "El Part Number (PN) contiene un prefijo de fórmula no permitido.",
        };
      }

      const pn = candidato.toUpperCase();
      if (!pn) {
        return { ok: false, motivo: "El Part Number (PN) no puede estar vacío." };
      }
      if (pn.length > 40) {
        return {
          ok: false,
          motivo: "El Part Number (PN) excede la longitud máxima permitida (40).",
        };
      }
      if (!PATRON_IDENTIFICADOR_SEGURO.test(pn)) {
        return {
          ok: false,
          motivo:
            "El Part Number (PN) solo puede contener letras (A-Z), dígitos (0-9) y '-', '_', '/', '.'.",
        };
      }

      return {
        ok: true,
        serial: null,
        pn,
        prefijoLimpiado,
        esPn: true,
        mensaje: prefijoLimpiado
          ? `PN normalizado (prefijo '${prefijoLimpiado}' removido).`
          : "PN válido.",
      };
    }

    // Modo serial
    let prefijoLimpiado = null;
    let candidato = limpio;

    let match = RE_PREFIJO_SERIAL_ANSI.exec(candidato);
    if (match) {
      prefijoLimpiado = "(S)";
      candidato = match[1].trim();
    } else if ((match = RE_PREFIJO_SERIAL_EXPLICITO.exec(candidato))) {
      prefijoLimpiado = `${match[1].toUpperCase().replace(/\s+/g, "")}:`;
      candidato = match[2].trim();
    }

    let serial = candidato.toUpperCase();
    if (!prefijoLimpiado) {
      const matchDi = PATRON_BARCODE_DI_LEXMARK.exec(serial);
      if (matchDi) {
        prefijoLimpiado = "S";
        serial = matchDi[1];
      }
    }

    if (iniciaConPrefijoPeligroso(serial)) {
      return {
        ok: false,
        motivo: "El número de serie contiene un prefijo de fórmula no permitido.",
      };
    }
    if (!serial) {
      return { ok: false, motivo: "El número de serie no puede estar vacío." };
    }
    if (serial.length > 64) {
      return {
        ok: false,
        motivo: "El número de serie excede la longitud máxima permitida (64).",
      };
    }
    if (!PATRON_IDENTIFICADOR_SEGURO.test(serial)) {
      return {
        ok: false,
        motivo:
          "El número de serie solo puede contener letras (A-Z), dígitos (0-9) y '-', '_', '/', '.'.",
      };
    }

    return {
      ok: true,
      serial,
      pn: null,
      prefijoLimpiado,
      esPn: false,
      mensaje: prefijoLimpiado
        ? `Serial normalizado (prefijo '${prefijoLimpiado}' removido).`
        : "Serial válido.",
    };
  }

  /* ==================== CONTROLADOR DEL MODO PISTOLA LECTORA ==================== */

  function inicializar(bridge) {
    const tabFotos = document.getElementById("tab-modo-fotos");
    const tabLector = document.getElementById("tab-modo-lector");
    const panelFotos = document.getElementById("panel-modo-fotos");
    const panelLector = document.getElementById("panel-lector-hid");
    const badgeFoco = document.getElementById("badge-foco-lector");
    const btnToggleSonido = document.getElementById("btn-toggle-sonido");
    const selectTipo = document.getElementById("select-lector-tipo");
    const inputPn = document.getElementById("input-lector-pn");
    const inputCantidad = document.getElementById("input-lector-cantidad");
    const chkDosPasos = document.getElementById("chk-lector-dos-pasos");
    const chkAutoguardar = document.getElementById("chk-lector-autoguardar");
    const indicadorPaso = document.getElementById("indicador-paso-lector");
    const btnReiniciarPaso = document.getElementById("btn-lector-reiniciar-paso");
    const inputHid = document.getElementById("input-lector-hid");
    const btnProcesar = document.getElementById("btn-lector-procesar");
    const ultimaLecturaBox = document.getElementById("lector-ultima-lectura");
    const contadorLeidosEl = document.getElementById("lector-contador-leidos");
    const contadorDuplicadosEl = document.getElementById("lector-contador-duplicados");
    const ultimoSerialEl = document.getElementById("lector-ultimo-serial");
    const colaFifoBox = document.getElementById("lector-cola-fifo-estado");

    if (!tabFotos || !tabLector || !panelFotos || !panelLector || !inputHid) {
      return null;
    }

    const sintetizador = crearSintetizadorAudio();

    const estadoHid = {
      modoActivo: false,
      sonidoActivo: true,
      dosPasos: false,
      pasoActual: "serial", // "pn" | "serial"
      autoguardar: false,
      contadorLeidos: 0,
      contadorDuplicados: 0,
      ultimoSerial: "—",
      colaFifo: [],
      procesandoFifo: false,
      fifoPausadaPorError: false,
      timerReenfoque: null,
    };

    const TIPOS_INPUT_NO_EDITABLES = new Set([
      "checkbox",
      "radio",
      "button",
      "submit",
      "reset",
      "file",
    ]);

    function esElementoEditableExterno(el) {
      if (!el || el === inputHid) return false;
      const tag = (el.tagName || "").toUpperCase();
      if (tag === "TEXTAREA" || tag === "SELECT") return true;
      if (tag === "INPUT") {
        const tipo = (el.type || "text").toLowerCase();
        return !TIPOS_INPUT_NO_EDITABLES.has(tipo);
      }
      return Boolean(el.isContentEditable);
    }

    function reproducirSiActivo(tipo) {
      if (estadoHid.sonidoActivo) {
        sintetizador.reproducirBeep(tipo);
      }
    }

    function actualizarContadores() {
      contadorLeidosEl.textContent = String(estadoHid.contadorLeidos);
      contadorDuplicadosEl.textContent = String(estadoHid.contadorDuplicados);
      ultimoSerialEl.textContent = estadoHid.ultimoSerial;
    }

    function mostrarUltimaLectura(mensaje, variante = "info") {
      ultimaLecturaBox.textContent = mensaje;
      ultimaLecturaBox.className = `lector-feedback lector-feedback-${variante}`;
    }

    function actualizarIndicadorPaso() {
      if (!estadoHid.dosPasos) {
        estadoHid.pasoActual = "serial";
        indicadorPaso.textContent = "Modo Solo Serial · Escanea el código de barras del SERIAL";
        indicadorPaso.className = "lector-paso-pill lector-paso-serial";
        inputHid.placeholder = "Escanea el SERIAL con la pistola (Enter o Tab)...";
        btnReiniciarPaso.classList.add("oculto");
        return;
      }

      if (estadoHid.pasoActual === "pn") {
        indicadorPaso.textContent = "Paso 1 de 2: Escanea el código de barras del PN";
        indicadorPaso.className = "lector-paso-pill lector-paso-pn";
        inputHid.placeholder = "Paso 1: Escanea el PN (ej. 56F4U00 o 1P56F4U00)...";
        btnReiniciarPaso.classList.add("oculto");
      } else {
        const pnActual = inputPn.value.trim().toUpperCase() || "(sin PN)";
        indicadorPaso.textContent = `Paso 2 de 2: Escanea el SERIAL (PN activo: ${pnActual})`;
        indicadorPaso.className = "lector-paso-pill lector-paso-serial";
        inputHid.placeholder = "Paso 2: Escanea el SERIAL del suministro...";
        btnReiniciarPaso.classList.remove("oculto");
      }
    }

    function actualizarBadgeFoco() {
      if (!estadoHid.modoActivo) return;
      const editandoExterno =
        bridge.hayModalAbierto() || esElementoEditableExterno(document.activeElement);
      if (!editandoExterno) {
        badgeFoco.textContent = "Lector activo · Listo para escanear";
        badgeFoco.className = "lector-foco-badge lector-foco-activo";
      } else {
        badgeFoco.textContent = "Editando otro campo · Al salir se reactiva";
        badgeFoco.className = "lector-foco-badge lector-foco-pausado";
      }
    }

    function enfocarInputLector() {
      if (!estadoHid.modoActivo || bridge.hayModalAbierto()) {
        actualizarBadgeFoco();
        return;
      }
      inputHid.focus({ preventScroll: true });
      actualizarBadgeFoco();
    }

    function programarReenfoque(delayMs = 150) {
      if (estadoHid.timerReenfoque !== null) {
        window.clearTimeout(estadoHid.timerReenfoque);
      }
      estadoHid.timerReenfoque = window.setTimeout(() => {
        estadoHid.timerReenfoque = null;
        if (
          estadoHid.modoActivo &&
          !bridge.hayModalAbierto() &&
          !esElementoEditableExterno(document.activeElement)
        ) {
          enfocarInputLector();
        } else {
          actualizarBadgeFoco();
        }
      }, delayMs);
    }

    function actualizarBotonSonido() {
      btnToggleSonido.textContent = estadoHid.sonidoActivo
        ? "Sonido beep: Activo"
        : "Sonido beep: Silenciado";
      btnToggleSonido.setAttribute("aria-pressed", String(estadoHid.sonidoActivo));
      btnToggleSonido.className = estadoHid.sonidoActivo
        ? "btn btn-secondary btn-sm lector-btn-sonido-on"
        : "btn btn-secondary btn-sm lector-btn-sonido-off";
    }

    function renderizarEstadoColaFifo(mensajeError = "") {
      colaFifoBox.replaceChildren();
      const pendientes = estadoHid.colaFifo.length;

      if (!estadoHid.fifoPausadaPorError && pendientes === 0 && !estadoHid.procesandoFifo) {
        colaFifoBox.classList.add("oculto");
        return;
      }

      colaFifoBox.classList.remove("oculto");

      if (estadoHid.fifoPausadaPorError) {
        colaFifoBox.className = "lector-fifo-box lector-fifo-error";
        const texto = document.createElement("span");
        texto.textContent =
          `${mensajeError || "Auto-guardar pausado por error."} ` +
          `(${pendientes} lectura(s) protegida(s) sin perder).`;
        colaFifoBox.appendChild(texto);

        const acciones = document.createElement("div");
        acciones.className = "lector-fifo-actions";

        const btnReintentar = document.createElement("button");
        btnReintentar.type = "button";
        btnReintentar.className = "btn btn-primary btn-sm";
        btnReintentar.textContent = "Reintentar ahora";
        btnReintentar.addEventListener("click", () => {
          estadoHid.fifoPausadaPorError = false;
          drenarColaFifo();
          enfocarInputLector();
        });

        const btnMoverCola = document.createElement("button");
        btnMoverCola.type = "button";
        btnMoverCola.className = "btn btn-secondary btn-sm";
        btnMoverCola.textContent = "Mover a Cola de Revisión";
        btnMoverCola.addEventListener("click", () => {
          const itemsAMover = estadoHid.colaFifo.splice(0, estadoHid.colaFifo.length);
          estadoHid.fifoPausadaPorError = false;
          itemsAMover.forEach((it) => {
            bridge.agregarItemDesdePistola({
              serial: it.serial,
              tipoProducto: it.tipoProducto,
              pn: it.pn,
              cantidad: it.cantidad,
              detalle: "Movido desde Auto-guardar",
            });
          });
          renderizarEstadoColaFifo();
          mostrarUltimaLectura(
            `${itemsAMover.length} lectura(s) movida(s) a la Cola de Revisión.`,
            "info"
          );
          enfocarInputLector();
        });

        acciones.appendChild(btnReintentar);
        acciones.appendChild(btnMoverCola);
        colaFifoBox.appendChild(acciones);
        return;
      }

      colaFifoBox.className = "lector-fifo-box lector-fifo-info";
      const texto = document.createElement("span");
      texto.textContent = `Auto-guardar en curso (cola secuencial FIFO): ${pendientes} pendiente(s)...`;
      colaFifoBox.appendChild(texto);
    }

    async function drenarColaFifo() {
      if (estadoHid.procesandoFifo || estadoHid.fifoPausadaPorError) return;
      if (estadoHid.colaFifo.length === 0) {
        renderizarEstadoColaFifo();
        return;
      }

      estadoHid.procesandoFifo = true;
      renderizarEstadoColaFifo();

      while (estadoHid.colaFifo.length > 0 && !estadoHid.fifoPausadaPorError) {
        const tarea = estadoHid.colaFifo[0];
        const archivo = bridge.obtenerArchivoExcel();
        if (!archivo) {
          estadoHid.fifoPausadaPorError = true;
          reproducirSiActivo("error");
          const msg = "Selecciona o crea primero un archivo Excel activo.";
          mostrarUltimaLectura(msg, "error");
          renderizarEstadoColaFifo(msg);
          break;
        }

        const payload = {
          archivo,
          serial: tarea.serial,
          tipo_producto: tarea.tipoProducto || null,
          pn: tarea.pn || null,
          cantidad: tarea.cantidad || 1,
          permitir_duplicado: false,
        };

        try {
          const { resp, data } = await bridge.fetchJsonSeguro("/api/v1/registrar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });

          if (resp.status === 409) {
            estadoHid.colaFifo.shift();
            estadoHid.contadorDuplicados += 1;
            actualizarContadores();
            reproducirSiActivo("duplicado");
            mostrarUltimaLectura(
              data.detalle || `Duplicado en hoja SP: ${tarea.serial} omitido.`,
              "warning"
            );
            renderizarEstadoColaFifo();
            continue;
          }

          if (resp.status === 423) {
            estadoHid.fifoPausadaPorError = true;
            reproducirSiActivo("error");
            const msg =
              data.detalle ||
              `Archivo bloqueado en Excel (HTTP 423). Serial ${tarea.serial} protegido en cola.`;
            mostrarUltimaLectura(msg, "error");
            bridge.mostrarBanner(msg, "warning");
            renderizarEstadoColaFifo(msg);
            break;
          }

          if (!resp.ok) {
            estadoHid.fifoPausadaPorError = true;
            reproducirSiActivo("error");
            const msg = data.detalle || `No se pudo guardar ${tarea.serial} en Excel.`;
            mostrarUltimaLectura(msg, "error");
            renderizarEstadoColaFifo(msg);
            break;
          }

          estadoHid.colaFifo.shift();
          estadoHid.contadorLeidos += 1;
          estadoHid.ultimoSerial = data.serial;
          actualizarContadores();
          bridge.registrarEnSpLocal(data.serial, data.fila_escrita);
          reproducirSiActivo("ok");
          mostrarUltimaLectura(
            `Guardado en Excel: ${data.serial} (fila ${data.fila_escrita}${data.fila_creada ? ", nueva fila creada" : ""}).`,
            "success"
          );
          renderizarEstadoColaFifo();
          await bridge.recargarHojaSp(data.fila_escrita, Boolean(data.fila_creada));
        } catch (err) {
          estadoHid.fifoPausadaPorError = true;
          reproducirSiActivo("error");
          const msg = `Error de conexión al guardar ${tarea.serial}: ${err.message}`;
          mostrarUltimaLectura(msg, "error");
          renderizarEstadoColaFifo(msg);
          break;
        }
      }

      estadoHid.procesandoFifo = false;
      if (!estadoHid.fifoPausadaPorError) {
        renderizarEstadoColaFifo();
      }
    }

    function estaPendienteEnFifo(serial) {
      return estadoHid.colaFifo.some((it) => it.serial === serial);
    }

    function aplicarPnEscaneado(valorCrudo) {
      const res = normalizarLecturaHidLocal(valorCrudo, "pn");
      if (!res.ok) {
        reproducirSiActivo("error");
        mostrarUltimaLectura(res.motivo, "error");
        return false;
      }

      inputPn.value = res.pn;
      const tipoInferido = bridge.inferirTipoPorPn(res.pn);
      if (tipoInferido) {
        selectTipo.value = tipoInferido;
      }
      reproducirSiActivo("ok");
      const textoTipo = tipoInferido ? ` · Tipo inferido: ${tipoInferido}` : "";
      const textoPrefijo = res.prefijoLimpiado
        ? ` (prefijo '${res.prefijoLimpiado}' limpiado)`
        : "";
      mostrarUltimaLectura(`PN activo: ${res.pn}${textoPrefijo}${textoTipo}`, "info");
      return true;
    }

    function procesarLecturaPrincipal() {
      const crudo = inputHid.value;
      inputHid.value = "";

      if (!crudo || !crudo.trim()) {
        enfocarInputLector();
        return;
      }

      // Flujo opcional de 2 pasos: Paso 1 captura PN
      if (estadoHid.dosPasos && estadoHid.pasoActual === "pn") {
        if (aplicarPnEscaneado(crudo)) {
          estadoHid.pasoActual = "serial";
          actualizarIndicadorPaso();
        }
        enfocarInputLector();
        return;
      }

      // Captura de SERIAL (Solo Serial o Paso 2 de 2 pasos)
      const res = normalizarLecturaHidLocal(crudo, "serial");
      if (!res.ok) {
        reproducirSiActivo("error");
        mostrarUltimaLectura(res.motivo, "error");
        enfocarInputLector();
        return;
      }

      const serial = res.serial;

      // Detección de duplicados en tiempo real: (a) cola de revisión o FIFO, (b) hoja SP en memoria
      if (bridge.existeSerialEnCola(serial) || estaPendienteEnFifo(serial)) {
        estadoHid.contadorDuplicados += 1;
        actualizarContadores();
        reproducirSiActivo("duplicado");
        mostrarUltimaLectura(
          `Duplicado bloqueado: ${serial} ya está en la cola actual.`,
          "warning"
        );
        enfocarInputLector();
        return;
      }

      const filaSp = bridge.obtenerFilaSerialEnSp(serial);
      if (filaSp !== null) {
        estadoHid.contadorDuplicados += 1;
        actualizarContadores();
        reproducirSiActivo("duplicado");
        mostrarUltimaLectura(
          `Duplicado bloqueado: ${serial} ya existe en la hoja SP (fila ${filaSp}).`,
          "warning"
        );
        enfocarInputLector();
        return;
      }

      const pn = inputPn.value.trim().toUpperCase();
      let tipoProducto = selectTipo.value || "";
      if (!tipoProducto && pn) {
        const tipoInferido = bridge.inferirTipoPorPn(pn);
        if (tipoInferido) {
          tipoProducto = tipoInferido;
          selectTipo.value = tipoInferido;
        }
      }
      const cantidad = Math.max(1, Number.parseInt(inputCantidad.value, 10) || 1);
      inputCantidad.value = String(cantidad);

      if (estadoHid.autoguardar) {
        estadoHid.colaFifo.push({ serial, tipoProducto, pn, cantidad });
        mostrarUltimaLectura(`Encolado para Auto-guardar: ${serial}...`, "info");
        if (estadoHid.dosPasos) {
          estadoHid.pasoActual = "pn";
          actualizarIndicadorPaso();
        }
        drenarColaFifo();
        enfocarInputLector();
        return;
      }

      // Modo por defecto: Cola de Revisión (< 100 ms, sin llamadas de red)
      const detalle = res.prefijoLimpiado
        ? `Pistola HID (prefijo '${res.prefijoLimpiado}' limpiado)`
        : "Pistola HID";

      bridge.agregarItemDesdePistola({
        serial,
        tipoProducto,
        pn,
        cantidad,
        detalle,
      });

      estadoHid.contadorLeidos += 1;
      estadoHid.ultimoSerial = serial;
      actualizarContadores();
      reproducirSiActivo("ok");

      const avisoPrefijo = res.prefijoLimpiado
        ? ` (prefijo '${res.prefijoLimpiado}' limpiado)`
        : "";
      mostrarUltimaLectura(
        `Agregado a cola: ${serial}${avisoPrefijo}${tipoProducto ? ` · ${tipoProducto}` : ""}${pn ? ` · PN ${pn}` : ""}`,
        "success"
      );

      if (estadoHid.dosPasos) {
        estadoHid.pasoActual = "pn";
        actualizarIndicadorPaso();
      }
      enfocarInputLector();
    }

    function cambiarModo(nuevoModo) {
      const activarLector = nuevoModo === "lector";
      estadoHid.modoActivo = activarLector;

      tabFotos.classList.toggle("activo", !activarLector);
      tabFotos.setAttribute("aria-pressed", String(!activarLector));
      tabLector.classList.toggle("activo", activarLector);
      tabLector.setAttribute("aria-pressed", String(activarLector));

      panelFotos.classList.toggle("oculto", activarLector);
      panelLector.classList.toggle("oculto", !activarLector);

      if (activarLector) {
        actualizarIndicadorPaso();
        enfocarInputLector();
      }
    }

    /* ==================== EVENTOS ==================== */

    tabFotos.addEventListener("click", () => cambiarModo("fotos"));
    tabLector.addEventListener("click", () => cambiarModo("lector"));

    btnToggleSonido.addEventListener("click", () => {
      estadoHid.sonidoActivo = !estadoHid.sonidoActivo;
      actualizarBotonSonido();
      if (estadoHid.sonidoActivo) {
        reproducirSiActivo("ok");
      }
      programarReenfoque(150);
    });

    badgeFoco.addEventListener("click", () => enfocarInputLector());

    selectTipo.addEventListener("change", () => {
      selectTipo.blur();
      programarReenfoque(150);
    });

    chkDosPasos.addEventListener("change", () => {
      estadoHid.dosPasos = chkDosPasos.checked;
      estadoHid.pasoActual = estadoHid.dosPasos ? "pn" : "serial";
      actualizarIndicadorPaso();
      programarReenfoque(150);
    });

    btnReiniciarPaso.addEventListener("click", () => {
      estadoHid.pasoActual = "pn";
      actualizarIndicadorPaso();
      programarReenfoque(150);
    });

    chkAutoguardar.addEventListener("change", () => {
      estadoHid.autoguardar = chkAutoguardar.checked;
      mostrarUltimaLectura(
        estadoHid.autoguardar
          ? "Auto-guardar activado: cada lectura válida se guardará secuencialmente en Excel."
          : "Modo Cola de Revisión activo: las lecturas se acumulan para guardar en 1 clic.",
        "info"
      );
      programarReenfoque(150);
    });

    function sincronizarTipoDesdePnLector(esChange = false) {
      const pnNorm = inputPn.value.trim().toUpperCase();
      const tipo = bridge.inferirTipoPorPn(pnNorm);
      if (tipo) {
        selectTipo.value = tipo;
        if (esChange) {
          inputPn.value = pnNorm;
          programarReenfoque(150);
        }
      }
    }

    inputPn.addEventListener("input", () => sincronizarTipoDesdePnLector(false));
    inputPn.addEventListener("change", () => sincronizarTipoDesdePnLector(true));

    inputPn.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === "Tab") {
        const val = inputPn.value.trim();
        if (!val) return;
        ev.preventDefault();
        aplicarPnEscaneado(val);
        enfocarInputLector();
      }
    });

    let teclaRedirigidaPendiente = null;

    inputHid.addEventListener("keydown", (ev) => {
      teclaRedirigidaPendiente = null;
      if (ev.key === "Enter" || ev.key === "Tab") {
        ev.preventDefault();
        procesarLecturaPrincipal();
      }
    });

    inputHid.addEventListener("beforeinput", (ev) => {
      if (
        teclaRedirigidaPendiente &&
        ev.inputType === "insertText" &&
        ev.data === teclaRedirigidaPendiente.key &&
        performance.now() - teclaRedirigidaPendiente.ts < 50
      ) {
        ev.preventDefault();
      }
      teclaRedirigidaPendiente = null;
    });

    btnProcesar.addEventListener("click", () => {
      procesarLecturaPrincipal();
      programarReenfoque(150);
    });

    // Captura global de teclado cuando el Modo Pistola está activo y el foco no está en otro campo editable.
    document.addEventListener("keydown", (ev) => {
      if (!estadoHid.modoActivo || bridge.hayModalAbierto()) return;
      if (document.activeElement === inputHid) return;
      if (esElementoEditableExterno(document.activeElement)) return;
      if (ev.ctrlKey || ev.altKey || ev.metaKey) return;

      if (ev.key.length === 1) {
        ev.preventDefault();
        inputHid.focus({ preventScroll: true });
        if (inputHid.value.length < 128) {
          inputHid.value += ev.key;
        }
        teclaRedirigidaPendiente = { key: ev.key, ts: performance.now() };
        actualizarBadgeFoco();
      } else if (
        (ev.key === "Enter" || ev.key === "Tab") &&
        inputHid.value.trim().length > 0
      ) {
        ev.preventDefault();
        inputHid.focus({ preventScroll: true });
        procesarLecturaPrincipal();
      }
    });

    // Actualización del indicador y auto-reenfoque tras salir de otros campos o volver a la ventana.
    document.addEventListener("focusin", () => {
      if (!estadoHid.modoActivo) return;
      actualizarBadgeFoco();
    });

    document.addEventListener("focusout", (ev) => {
      if (!estadoHid.modoActivo) return;
      if (esElementoEditableExterno(ev.target)) {
        programarReenfoque(150);
      } else {
        window.setTimeout(() => actualizarBadgeFoco(), 0);
      }
    });

    window.addEventListener("focus", () => {
      if (!estadoHid.modoActivo) return;
      programarReenfoque(150);
    });

    panelLector.addEventListener("click", (ev) => {
      if (!estadoHid.modoActivo || bridge.hayModalAbierto()) return;
      const objetivo = ev.target;
      if (objetivo && objetivo.closest("input, select, textarea, label, a")) {
        return;
      }
      programarReenfoque(150);
    });

    actualizarBotonSonido();
    actualizarIndicadorPaso();
    actualizarContadores();

    return {
      cambiarModo,
      enfocarInputLector,
      actualizarBadgeFoco,
      esModoActivo: () => estadoHid.modoActivo,
    };
  }

  window.LectorHidModule = {
    inicializar,
    normalizarLecturaHidLocal,
    crearSintetizadorAudio,
  };
})();
