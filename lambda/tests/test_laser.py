"""Pruebas de la barrera láser: EncenderLaserIntent, ApagarLaserIntent y EstadoBarreraIntent.

Atributo del Shadow laser = "encendido" | "apagado". La skill lo escribe en desired con
"origen": "voz" y espera a que el ESP32 lo confirme en reported, igual que con la alarma.
La barrera ("libre" | "cortada" | "inactiva"), los cortes y el último corte solo se leen.
"""
import pytest

from tests.harness import NOW, THING, Harness
from vigilante.device_state import DeviceState


@pytest.fixture
def h():
    harness = Harness()
    harness.say("02_vincular.json")
    harness.data.set_reported(THING, puerta="cerrada", modo="automatico", alarma="apagada",
                              laser="encendido", barrera="libre", cortes=0, ultimo_corte=0,
                              origen="inicio", sensor_listo=True)
    return harness


def desired(h):
    return h.shadow_state()["desired"]


def reported(h):
    return h.shadow_state()["reported"]


# ---------- EncenderLaserIntent / ApagarLaserIntent ----------

def test_apagar_laser_escribe_desired_con_origen_voz_y_confirma(h):
    text = h.say("19_apagar_laser.json")
    assert "Listo, el láser quedó apagado" in text
    assert desired(h) == {"laser": "apagado", "origen": "voz"}
    assert reported(h)["laser"] == "apagado"
    assert reported(h)["origen"] == "voz"


def test_encender_laser_escribe_desired_con_origen_voz_y_confirma(h):
    h.data.set_reported(THING, laser="apagado", barrera="inactiva")
    text = h.say("18_encender_laser.json")
    assert "Listo, el láser quedó encendido" in text
    assert desired(h) == {"laser": "encendido", "origen": "voz"}
    assert reported(h)["laser"] == "encendido"


def test_encender_laser_ya_encendido_no_escribe(h):
    assert "El láser ya está encendido" in h.say("18_encender_laser.json")
    assert "desired" not in h.shadow_state()


def test_apagar_laser_ya_apagado_no_escribe(h):
    h.data.set_reported(THING, laser="apagado", barrera="inactiva")
    assert "El láser ya está apagado" in h.say("19_apagar_laser.json")
    assert "desired" not in h.shadow_state()


def test_laser_sin_confirmar_queda_pendiente():
    h = Harness(device_online=False)
    h.say("02_vincular.json")
    h.data.set_reported(THING, laser="apagado", barrera="inactiva", modo="automatico")
    assert "aún no la confirmó" in h.say("18_encender_laser.json")
    assert h.clock.t >= 3.0                         # esperó el tiempo de confirmación
    assert "orden pendiente para dejar el láser encendido" in h.say("20_estado_barrera.json")


def test_laser_sin_vinculacion_indica_como_vincular():
    h = Harness()
    assert "Aún no tienes un dispositivo vinculado" in h.say("18_encender_laser.json")
    assert h.data.shadows == {}


# ---------- EstadoBarreraIntent ----------

def test_estado_barrera_con_laser_apagado_no_vigila(h):
    h.data.set_reported(THING, laser="apagado", barrera="inactiva")
    text = h.say("20_estado_barrera.json")
    assert "la barrera no está vigilando" in text
    assert "desired" not in h.shadow_state()       # solo lee reported


def test_estado_barrera_libre(h):
    text = h.say("20_estado_barrera.json")
    assert "La barrera está activa y libre." in text
    assert "Se cortó" not in text


def test_estado_barrera_cortada(h):
    h.data.set_reported(THING, barrera="cortada", cortes=1, ultimo_corte=NOW)
    text = h.say("20_estado_barrera.json")
    assert "la barrera está cortada ahora mismo" in text.lower()
    assert "modo bloqueo" not in text


def test_estado_barrera_cortada_en_bloqueo_lo_dice(h):
    h.data.set_reported(THING, modo="bloqueo", barrera="cortada", cortes=1, ultimo_corte=NOW)
    text = h.say("20_estado_barrera.json")
    assert "la barrera está cortada ahora mismo" in text.lower()
    assert "modo bloqueo" in text


def test_estado_barrera_con_cortes_dice_cuantos_y_hace_cuanto(h):
    # El reloj de la skill marca NOW + 30: el último corte fue 5 minutos antes.
    h.data.set_reported(THING, cortes=3, ultimo_corte=NOW + 30 - 300)
    text = h.say("20_estado_barrera.json")
    assert "se cortó 3 veces desde que se encendió el dispositivo" in text.lower()
    assert "El último corte fue hace 5 minutos." in text


def test_estado_barrera_un_corte_en_singular(h):
    h.data.set_reported(THING, cortes=1, ultimo_corte=NOW)
    assert "Se cortó 1 vez desde" in h.say("20_estado_barrera.json")


def test_estado_barrera_corte_sin_hora_no_dice_hace_cuanto(h):
    h.data.set_reported(THING, cortes=2, ultimo_corte=0)
    text = h.say("20_estado_barrera.json")
    assert "Se cortó 2 veces" in text
    assert "El último corte" not in text


def test_estado_barrera_en_modo_manual_avisa_que_solo_se_registra(h):
    h.data.set_reported(THING, modo="manual")
    assert "En modo manual un corte solo se registra" in h.say("20_estado_barrera.json")


@pytest.mark.parametrize("mode", ["automatico", "bloqueo"])
def test_estado_barrera_fuera_de_manual_no_da_el_aviso(h, mode):
    h.data.set_reported(THING, modo=mode)
    assert "En modo manual" not in h.say("20_estado_barrera.json")


def test_estado_barrera_con_firmware_sin_laser():
    h = Harness()
    h.say("02_vincular.json")
    h.data.set_reported(THING, puerta="cerrada", alarma="apagada")
    assert "todavía no informó el estado de la barrera láser" in h.say("20_estado_barrera.json")


def test_estado_barrera_sin_reportes():
    h = Harness()
    h.say("02_vincular.json")
    assert "todavía no ha enviado datos" in h.say("20_estado_barrera.json")


# ---------- DeviceState ----------

def test_device_state_lee_el_laser_y_la_barrera():
    state = DeviceState.from_shadow({"state": {
        "desired": {"laser": "apagado", "origen": "voz"},
        "reported": {"laser": "encendido", "barrera": "cortada", "cortes": 4,
                     "ultimo_corte": 1_800_000_000}}})
    assert state.laser == "encendido"
    assert state.desired_laser == "apagado"
    assert state.laser_pending
    assert state.beam == "cortada"
    assert state.cuts == 4
    assert state.last_cut == 1_800_000_000


def test_device_state_sin_barrera_usa_valores_neutros():
    state = DeviceState.from_shadow({"state": {"reported": {"puerta": "cerrada"}}})
    assert state.laser is None
    assert state.beam is None
    assert state.cuts == 0
    assert state.last_cut == 0
    assert not state.laser_pending


def test_device_state_laser_en_null_no_es_pendiente():
    state = DeviceState.from_shadow({"state": {
        "desired": {"laser": None}, "reported": {"laser": "encendido"}}})
    assert not state.laser_pending


def test_la_ayuda_y_la_bienvenida_mencionan_la_barrera():
    h = Harness()
    help_text = h.ask("AMAZON.HelpIntent")
    assert "enciende o apaga el láser" in help_text
    assert "cómo está la barrera" in help_text
    h.say("02_vincular.json")
    welcome = h.launch()
    assert "enciende o apaga el láser" in welcome
    assert "cómo está la barrera" in welcome
