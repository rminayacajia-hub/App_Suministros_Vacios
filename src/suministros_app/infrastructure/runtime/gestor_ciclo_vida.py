"""Gestor thread-safe de ciclo de vida del servidor local y apagado limpio."""

from __future__ import annotations

import hmac
import logging
import secrets
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class GestorCicloVidaServidor:
    """Coordina sesiones activas del navegador, protección Excel y apagado limpio.

    - Genera un token efímero en RAM para autenticar endpoints locales de ciclo de vida.
    - Protege escrituras críticas en Excel mediante `operacion_critica()`.
    - Soporta reloj inyectable (`reloj`) para pruebas unitarias deterministas sin esperas reales.
    """

    def __init__(
        self,
        habilitado: bool = False,
        gracia_cierre_segundos: float = 8.0,
        timeout_inactividad_segundos: float = 20.0,
        on_apagar: Callable[[], None] | None = None,
        *,
        gracia_arranque_segundos: float = 45.0,
        max_sesiones: int = 64,
        intervalo_vigilancia_segundos: float = 0.5,
        retardo_apagado_inmediato_segundos: float = 0.3,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self._habilitado = bool(habilitado)
        self._gracia_cierre_segundos = float(gracia_cierre_segundos)
        self._timeout_inactividad_segundos = float(timeout_inactividad_segundos)
        self._gracia_arranque_segundos = float(gracia_arranque_segundos)
        self._max_sesiones = max(1, int(max_sesiones))
        self._intervalo_vigilancia_segundos = max(0.05, float(intervalo_vigilancia_segundos))
        self._retardo_apagado_inmediato_segundos = max(
            0.0, float(retardo_apagado_inmediato_segundos)
        )
        self._reloj = reloj
        self._on_apagar = on_apagar

        self._token_sesion = secrets.token_urlsafe(32)
        self._lock = threading.RLock()
        self._sesiones: dict[str, float] = {}
        self._escrituras_activas: int = 0
        self._hubo_clientes: bool = False
        self._iniciado_en: float = self._reloj()
        self._cierre_programado_desde: float | None = None
        self._apagado_diferido_por_escritura: bool = False
        self._apagado_inmediato_pendiente: bool = False
        self._apagado_disparado: bool = False

        self._evento_detener = threading.Event()
        self._hilo_vigilante: threading.Thread | None = None
        self._timer_apagado: threading.Timer | None = None

    @property
    def token_sesion(self) -> str:
        """Retorna el token efímero de sesión generado en memoria RAM."""
        return self._token_sesion

    @property
    def habilitado(self) -> bool:
        """Indica si el auto-apagado por inactividad/cierre está habilitado."""
        return self._habilitado

    @property
    def clientes_activos(self) -> int:
        """Cantidad actual de pestañas/clientes activos registrados."""
        with self._lock:
            return len(self._sesiones)

    @property
    def escrituras_activas(self) -> int:
        """Cantidad de operaciones críticas de escritura Excel en curso."""
        with self._lock:
            return self._escrituras_activas

    @property
    def apagado_disparado(self) -> bool:
        """Indica si el callback de apagado ya fue disparado."""
        with self._lock:
            return self._apagado_disparado

    def validar_token(self, candidato: str | None) -> bool:
        """Valida un token candidato usando comparación en tiempo constante."""
        if not isinstance(candidato, str) or not candidato:
            return False
        return hmac.compare_digest(self._token_sesion, candidato)

    def establecer_callback_apagado(self, callback: Callable[[], None] | None) -> None:
        """Configura o reemplaza el callback que solicita el apagado limpio del servidor."""
        with self._lock:
            self._on_apagar = callback

    def configurar_habilitado(self, habilitado: bool) -> None:
        """Actualiza si el auto-apagado automático se encuentra habilitado."""
        with self._lock:
            self._habilitado = bool(habilitado)
            if self._habilitado:
                self._iniciado_en = self._reloj()

    def _purgar_expiradas_bloqueado(self, ahora: float) -> None:
        """Elimina sesiones cuyo último heartbeat superó el timeout de inactividad."""
        expiradas = [
            cid
            for cid, ultimo_latido in self._sesiones.items()
            if (ahora - ultimo_latido) >= self._timeout_inactividad_segundos
        ]
        for cid in expiradas:
            self._sesiones.pop(cid, None)

    def registrar_heartbeat(self, client_id: str) -> int:
        """Registra o renueva el latido de una pestaña y cancela cierres pendientes."""
        with self._lock:
            ahora = self._reloj()
            self._purgar_expiradas_bloqueado(ahora)

            if client_id not in self._sesiones and len(self._sesiones) >= self._max_sesiones:
                mas_antiguo = min(self._sesiones, key=self._sesiones.__getitem__)
                self._sesiones.pop(mas_antiguo, None)

            self._sesiones[client_id] = ahora
            self._hubo_clientes = True
            self._cierre_programado_desde = None
            self._apagado_diferido_por_escritura = False
            return len(self._sesiones)

    def notificar_cierre(self, client_id: str) -> int:
        """Registra el cierre de una pestaña e inicia la gracia si era la última activa."""
        with self._lock:
            ahora = self._reloj()
            self._sesiones.pop(client_id, None)
            self._purgar_expiradas_bloqueado(ahora)

            if not self._sesiones and self._habilitado and not self._apagado_disparado:
                if self._cierre_programado_desde is None:
                    self._cierre_programado_desde = ahora
            return len(self._sesiones)

    def solicitar_apagado_inmediato(self) -> bool:
        """Solicita apagado manual inmediato (botón Salir), respetando escrituras activas."""
        disparar_ahora = False
        retardo = 0.0

        with self._lock:
            if self._apagado_disparado:
                return False
            self._apagado_inmediato_pendiente = True
            if self._escrituras_activas > 0:
                logger.info(
                    "Apagado manual diferido hasta completar %d escritura(s) Excel activa(s).",
                    self._escrituras_activas,
                )
                return True
            retardo = self._retardo_apagado_inmediato_segundos
            if retardo <= 0.0:
                disparar_ahora = True
            else:
                self._programar_timer_apagado_bloqueado(retardo)

        if disparar_ahora:
            self._ejecutar_apagado()
        return True

    def _programar_timer_apagado_bloqueado(self, retardo: float) -> None:
        """Programa la ejecución del callback tras un breve retardo (requiere `_lock`)."""
        if self._timer_apagado is not None:
            self._timer_apagado.cancel()
        timer = threading.Timer(retardo, self._ejecutar_apagado)
        timer.daemon = True
        self._timer_apagado = timer
        timer.start()

    def _ejecutar_apagado(self) -> bool:
        """Dispara `on_apagar` de forma idempotente (como máximo una vez) fuera del lock."""
        callback: Callable[[], None] | None = None
        with self._lock:
            if self._apagado_disparado:
                return False
            if self._escrituras_activas > 0:
                self._apagado_diferido_por_escritura = True
                return False
            self._apagado_disparado = True
            self._apagado_diferido_por_escritura = False
            self._apagado_inmediato_pendiente = False
            callback = self._on_apagar

        logger.info("Iniciando apagado limpio del servidor local.")
        if callback is not None:
            callback()
        return True

    @contextmanager
    def operacion_critica(self) -> Iterator[None]:
        """Protege una escritura Excel para evitar apagados mientras está en curso."""
        with self._lock:
            self._escrituras_activas += 1
        try:
            yield
        finally:
            disparar_diferido = False
            programar_inmediato = False
            retardo = 0.0
            with self._lock:
                self._escrituras_activas = max(0, self._escrituras_activas - 1)
                if self._escrituras_activas == 0 and not self._apagado_disparado:
                    if self._apagado_inmediato_pendiente:
                        retardo = self._retardo_apagado_inmediato_segundos
                        if retardo <= 0.0:
                            disparar_diferido = True
                        else:
                            programar_inmediato = True
                    elif self._apagado_diferido_por_escritura:
                        disparar_diferido = True

                if programar_inmediato:
                    self._programar_timer_apagado_bloqueado(retardo)

            if disparar_diferido:
                self._ejecutar_apagado()

    def evaluar_estado(self) -> bool:
        """Evalúa inactividad y ventana de gracia; dispara apagado si corresponde."""
        debe_apagar = False
        with self._lock:
            if not self._habilitado or self._apagado_disparado:
                return False

            ahora = self._reloj()
            self._purgar_expiradas_bloqueado(ahora)

            if self._sesiones:
                self._cierre_programado_desde = None
                self._apagado_diferido_por_escritura = False
                return False

            if self._hubo_clientes:
                if self._cierre_programado_desde is None:
                    self._cierre_programado_desde = ahora
                transcurrido = ahora - self._cierre_programado_desde
                if transcurrido >= self._gracia_cierre_segundos:
                    if self._escrituras_activas > 0:
                        self._apagado_diferido_por_escritura = True
                        return False
                    debe_apagar = True
            else:
                if (ahora - self._iniciado_en) >= self._gracia_arranque_segundos:
                    if self._escrituras_activas > 0:
                        self._apagado_diferido_por_escritura = True
                        return False
                    debe_apagar = True

        if debe_apagar:
            return self._ejecutar_apagado()
        return False

    def _bucle_vigilancia(self) -> None:
        """Bucle daemon que evalúa periódicamente el estado hasta recibir detención."""
        while not self._evento_detener.wait(self._intervalo_vigilancia_segundos):
            if self.evaluar_estado():
                break

    def iniciar(self) -> None:
        """Inicia el hilo vigilante de inactividad únicamente si `habilitado=True`."""
        with self._lock:
            if not self._habilitado:
                return
            if self._hilo_vigilante is not None and self._hilo_vigilante.is_alive():
                return
            self._iniciado_en = self._reloj()
            self._evento_detener.clear()
            self._hilo_vigilante = threading.Thread(
                target=self._bucle_vigilancia,
                name="vigilante-ciclo-vida",
                daemon=True,
            )
            self._hilo_vigilante.start()

    def detener(self) -> None:
        """Detiene limpiamente el hilo vigilante y cancela cualquier timer pendiente."""
        self._evento_detener.set()
        with self._lock:
            timer = self._timer_apagado
            self._timer_apagado = None
            hilo = self._hilo_vigilante
            self._hilo_vigilante = None

        if timer is not None:
            timer.cancel()
        if hilo is not None and hilo.is_alive() and hilo is not threading.current_thread():
            hilo.join(timeout=2.0)
