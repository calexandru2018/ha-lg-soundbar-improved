"""Integration tests: setup, availability and commands, with a fake soundbar client.

``LGSoundbarClient`` is replaced by ``FakeClient``, which answers ``get`` requests
from an in-memory state and lets a test drop or restore the connection, so the
coordinator and entities are exercised end to end without a network.
"""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_NAME, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lg_soundbar_improved.const import CONF_HOST, DOMAIN
from custom_components.lg_soundbar_improved.protocol import (
    MSG_EQ,
    MSG_FUNC,
    MSG_PRODUCT,
    MSG_SETTING,
    MSG_SPK,
    MSG_UPDATE,
)

UNIQUE_ID = "test-soundbar-uuid"

BAR_STATE: dict[str, dict[str, Any]] = {
    MSG_SPK: {
        "b_powerstatus": True,
        "i_vol": 6,
        "i_vol_max": 100,
        "b_mute": False,
        "s_audio_source": " PCM ",
        "b_spotify_connect": False,
        "b_wow_connect": False,
    },
    MSG_SETTING: {
        "b_night_time": False,
        "b_rear": False,
        "i_rear_level": 6,
        "i_calibration_status": 3,
    },
    MSG_EQ: {"i_curr_eq": 19, "ai_eq_list": [19, 26]},
    MSG_FUNC: {"i_curr_func": 6, "ai_func_list": [6, 7]},
    MSG_PRODUCT: {"s_model_name": "S80TR", "s_dev_mac": "44:27:45:00:00:01"},
    MSG_UPDATE: {
        "b_update": False,
        "o_system_ver": {
            "s_main": "2603231",
            "s_micom": "2606101",
            "s_c4a": "1.68.cast_20240607",
        },
    },
}


class FakeClient:
    """Stands in for LGSoundbarClient; driven by the test."""

    instances: list[FakeClient] = []
    # Class-level switches, read when a client is created.
    start_connected = True

    def __init__(
        self,
        host: str,
        port: int = 9741,
        on_message=None,
        on_availability=None,
        read_timeout: float = 120.0,
    ) -> None:
        self.host = host
        self.read_timeout = read_timeout
        self._on_message = on_message
        self._on_availability = on_availability
        self.available = FakeClient.start_connected
        self.state = {msg: dict(data) for msg, data in BAR_STATE.items()}
        self.answer_polls = True
        self.fail_sends = False
        self.sent: list[tuple[str, dict]] = []
        self.closed = False
        FakeClient.instances.append(self)

    # -- client API used by the coordinator --
    def request_all(self) -> None:
        if not self.available:
            raise ConnectionError("soundbar not connected")
        if self.answer_polls:
            for message, data in self.state.items():
                self._on_message({"msg": message, "data": dict(data)})

    def set(self, message: str, data: dict) -> None:
        if not self.available or self.fail_sends:
            raise ConnectionError("send to soundbar failed: [Errno 32] Broken pipe")
        self.sent.append((message, data))
        self.state[message].update(data)

    def close(self) -> None:
        self.closed = True

    # -- test controls --
    def drop(self) -> None:
        self.available = False
        self._on_availability(False)

    def reconnect(self) -> None:
        self.available = True
        self._on_availability(True)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration from custom_components/."""
    yield


@pytest.fixture(autouse=True)
def fake_client():
    FakeClient.instances = []
    FakeClient.start_connected = True
    with (
        patch(
            "custom_components.lg_soundbar_improved.coordinator.LGSoundbarClient",
            FakeClient,
        ),
        patch(
            "custom_components.lg_soundbar_improved.coordinator.RESPONSE_GRACE", 0.01
        ),
    ):
        yield FakeClient


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=UNIQUE_ID,
        data={CONF_HOST: "192.0.2.10", CONF_NAME: "LG Soundbar"},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _wait_for_state(hass: HomeAssistant, entity_id: str, expected: str) -> None:
    """Wait for a state that arrives via the client's thread-safe callbacks.

    Replies are delivered from an executor thread with call_soon_threadsafe, so
    they can land after a single async_block_till_done() returns.
    """
    for _ in range(20):
        await hass.async_block_till_done()
        if hass.states.get(entity_id).state == expected:
            return
        await asyncio.sleep(0.01)
    assert hass.states.get(entity_id).state == expected


def _entity_id(hass: HomeAssistant, domain: str, suffix: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(
        domain, DOMAIN, f"{UNIQUE_ID}_{suffix}"
    )


async def test_setup_creates_entities(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED

    player = _entity_id(hass, "media_player", "media_player")
    assert hass.states.get(player).state == STATE_ON
    # Only fields the bar reports get an entity.
    assert _entity_id(hass, "switch", "b_night_time") is not None
    assert _entity_id(hass, "switch", "b_neuralx") is None


async def test_unreachable_bar_retries_setup(hass: HomeAssistant, fake_client) -> None:
    fake_client.start_connected = False
    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    # The background client is shut down, not leaked.
    assert fake_client.instances[0].closed


async def test_lost_connection_goes_unavailable_and_recovers(
    hass: HomeAssistant, fake_client
) -> None:
    await _setup(hass)
    player = _entity_id(hass, "media_player", "media_player")
    client = fake_client.instances[0]

    client.drop()
    await _wait_for_state(hass, player, STATE_UNAVAILABLE)

    # While it was away the bar was switched off; reconnecting fetches that.
    client.state[MSG_SPK]["b_powerstatus"] = False
    client.reconnect()
    await _wait_for_state(hass, player, STATE_OFF)


async def test_unanswered_poll_does_not_report_stale_state(
    hass: HomeAssistant, fake_client
) -> None:
    entry = await _setup(hass)
    player = _entity_id(hass, "media_player", "media_player")
    client = fake_client.instances[0]
    assert hass.states.get(player).state == STATE_ON

    client.answer_polls = False
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(player).state == STATE_UNAVAILABLE


async def test_command_while_disconnected_raises_clear_error(
    hass: HomeAssistant, fake_client
) -> None:
    await _setup(hass)
    player = _entity_id(hass, "media_player", "media_player")
    fake_client.instances[0].available = False

    with pytest.raises(HomeAssistantError, match="not connected"):
        await hass.services.async_call(
            "media_player", "turn_on", {"entity_id": player}, blocking=True
        )


async def test_failed_send_raises_clear_error(hass: HomeAssistant, fake_client) -> None:
    await _setup(hass)
    player = _entity_id(hass, "media_player", "media_player")
    fake_client.instances[0].fail_sends = True

    with pytest.raises(HomeAssistantError, match="Could not send"):
        await hass.services.async_call(
            "media_player", "turn_off", {"entity_id": player}, blocking=True
        )


async def test_read_timeout_follows_scan_interval(
    hass: HomeAssistant, fake_client
) -> None:
    await _setup(hass)
    # Default scan interval 30 s -> 3 polls, but never below 90 s.
    assert fake_client.instances[0].read_timeout == 90


async def test_surround_switch_reads_and_writes_b_rear(
    hass: HomeAssistant, fake_client
) -> None:
    await _setup(hass)
    surround = _entity_id(hass, "switch", "b_rear")
    assert surround is not None
    assert hass.states.get(surround).state == STATE_OFF

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": surround}, blocking=True
    )
    assert fake_client.instances[0].sent[-1] == (MSG_SETTING, {"b_rear": True})
    assert hass.states.get(surround).state == STATE_ON

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": surround}, blocking=True
    )
    assert fake_client.instances[0].sent[-1] == (MSG_SETTING, {"b_rear": False})


async def test_no_surround_switch_when_bar_lacks_b_rear(
    hass: HomeAssistant, fake_client
) -> None:
    del BAR_STATE[MSG_SETTING]["b_rear"]
    try:
        await _setup(hass)
        assert _entity_id(hass, "switch", "b_rear") is None
    finally:
        BAR_STATE[MSG_SETTING]["b_rear"] = False


async def test_sound_mode_and_input_selects_are_controls(
    hass: HomeAssistant, fake_client
) -> None:
    await _setup(hass)
    registry = er.async_get(hass)
    sound_mode = _entity_id(hass, "select", "sound_mode")
    source = _entity_id(hass, "select", "input")
    assert sound_mode is not None and source is not None
    # Everyday controls: no entity category, so HA lists them under Controls.
    assert registry.async_get(sound_mode).entity_category is None
    assert registry.async_get(source).entity_category is None

    state = hass.states.get(sound_mode)
    assert state.state == "AI Sound Pro"
    assert state.attributes["options"] == ["AI Sound Pro", "Clear Voice Pro"]
    assert hass.states.get(source).state == "HDMI"
    assert hass.states.get(source).attributes["options"] == ["HDMI", "ARC"]

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": sound_mode, "option": "Clear Voice Pro"},
        blocking=True,
    )
    assert fake_client.instances[0].sent[-1] == (MSG_EQ, {"i_curr_eq": 26})
    assert hass.states.get(sound_mode).state == "Clear Voice Pro"

    await hass.services.async_call(
        "select", "select_option", {"entity_id": source, "option": "ARC"}, blocking=True
    )
    assert fake_client.instances[0].sent[-1] == (MSG_FUNC, {"i_curr_func": 7})
    assert hass.states.get(source).state == "ARC"


async def test_sound_modes_the_app_never_offers_are_hidden(
    hass: HomeAssistant, fake_client
) -> None:
    # An S80TR advertises "User" (5) and unnamed IDs 23-25 next to its real modes.
    BAR_STATE[MSG_EQ] = {"i_curr_eq": 19, "ai_eq_list": [19, 5, 23, 24, 26, 15]}
    try:
        await _setup(hass)
        shown = ["AI Sound Pro", "Clear Voice Pro", "Dolby Atmos"]
        sound_mode = _entity_id(hass, "select", "sound_mode")
        player = _entity_id(hass, "media_player", "media_player")
        assert hass.states.get(sound_mode).attributes["options"] == shown
        assert hass.states.get(player).attributes["sound_mode_list"] == shown

        # If the bar is in a hidden mode anyway, it's still shown as current.
        client = fake_client.instances[0]
        client.state[MSG_EQ]["i_curr_eq"] = 23
        client.request_all()
        await _wait_for_state(hass, sound_mode, "Mode 23")
        assert hass.states.get(sound_mode).attributes["options"] == [
            "AI Sound Pro",
            "Mode 23",
            "Clear Voice Pro",
            "Dolby Atmos",
        ]
    finally:
        BAR_STATE[MSG_EQ] = {"i_curr_eq": 19, "ai_eq_list": [19, 26]}


async def test_unlisted_current_input_is_shown_not_unknown(
    hass: HomeAssistant, fake_client
) -> None:
    # An S80TR on the TV's HDMI eARC reports input 20 but lists only 15 (and others).
    BAR_STATE[MSG_FUNC] = {"i_curr_func": 20, "ai_func_list": [15, 1, 0]}
    try:
        await _setup(hass)
        source = _entity_id(hass, "select", "input")
        player = _entity_id(hass, "media_player", "media_player")
        assert hass.states.get(source).state == "HDMI eARC"
        assert hass.states.get(source).attributes["options"] == [
            "Optical/HDMI ARC",
            "Bluetooth",
            "Wi-Fi",
            "HDMI eARC",
        ]
        assert hass.states.get(player).attributes["source"] == "HDMI eARC"
    finally:
        BAR_STATE[MSG_FUNC] = {"i_curr_func": 6, "ai_func_list": [6, 7]}


async def test_content_format_sensor_reports_decoded_format(
    hass: HomeAssistant, fake_client
) -> None:
    await _setup(hass)
    sensor = _entity_id(hass, "sensor", "content_format")
    assert sensor is not None
    # The bar pads the value (" PCM "); the sensor trims it.
    assert hass.states.get(sensor).state == "PCM"

    # It follows the incoming stream, pushed in real time.
    client = fake_client.instances[0]
    client.state[MSG_SPK]["s_audio_source"] = "Dolby Atmos"
    client.request_all()
    await _wait_for_state(hass, sensor, "Dolby Atmos")


async def test_status_binary_sensors_read_their_fields(
    hass: HomeAssistant, fake_client
) -> None:
    await _setup(hass)
    spotify = _entity_id(hass, "binary_sensor", "b_spotify_connect")
    wowcast = _entity_id(hass, "binary_sensor", "b_wow_connect")
    assert spotify is not None
    assert wowcast is not None
    assert hass.states.get(spotify).state == STATE_OFF
    assert hass.states.get(wowcast).state == STATE_OFF

    client = fake_client.instances[0]
    client.state[MSG_SPK]["b_spotify_connect"] = True
    client.request_all()
    await _wait_for_state(hass, spotify, STATE_ON)


async def test_calibration_status_sensor_maps_and_shows_progress(
    hass: HomeAssistant, fake_client
) -> None:
    await _setup(hass)
    sensor = _entity_id(hass, "sensor", "calibration_status")
    assert sensor is not None
    # i_calibration_status 3 -> calibrated, and no stale progress at rest.
    assert hass.states.get(sensor).state == "calibrated"
    assert "progress" not in hass.states.get(sensor).attributes

    # While measuring it maps to "measuring" and surfaces live progress.
    client = fake_client.instances[0]
    client.state[MSG_SETTING]["i_calibration_status"] = 1
    client.state[MSG_SETTING]["i_progress"] = 45
    client.request_all()
    await _wait_for_state(hass, sensor, "measuring")
    assert hass.states.get(sensor).attributes["progress"] == 45


async def test_no_calibration_sensor_when_bar_lacks_the_field(
    hass: HomeAssistant, fake_client
) -> None:
    # Bars that don't report calibration state get no calibration sensor.
    del BAR_STATE[MSG_SETTING]["i_calibration_status"]
    try:
        await _setup(hass)
        assert _entity_id(hass, "sensor", "calibration_status") is None
    finally:
        BAR_STATE[MSG_SETTING]["i_calibration_status"] = 3


async def test_firmware_version_sensors_and_device_field(
    hass: HomeAssistant, fake_client
) -> None:
    await _setup(hass)
    # Main, micom and Google Cast each get their own diagnostic sensor.
    for suffix, expected in (
        ("firmware_version", "2603231"),
        ("micom_version", "2606101"),
        ("cast_version", "1.68.cast_20240607"),
    ):
        sensor = _entity_id(hass, "sensor", suffix)
        assert sensor is not None, suffix
        assert hass.states.get(sensor).state == expected

    # The main version also shows as the device's Firmware field.
    main_sensor = _entity_id(hass, "sensor", "firmware_version")
    device_id = er.async_get(hass).async_get(main_sensor).device_id
    device = dr.async_get(hass).async_get(device_id)
    assert device is not None
    assert device.sw_version == "2603231"


async def test_no_firmware_sensors_when_bar_lacks_version(
    hass: HomeAssistant, fake_client
) -> None:
    # Bars that don't report UPDATE_VIEW_INFO get no firmware sensors.
    saved = BAR_STATE.pop(MSG_UPDATE)
    try:
        await _setup(hass)
        for suffix in ("firmware_version", "micom_version", "cast_version"):
            assert _entity_id(hass, "sensor", suffix) is None, suffix
    finally:
        BAR_STATE[MSG_UPDATE] = saved


async def test_firmware_version_follows_a_silent_update(
    hass: HomeAssistant, fake_client
) -> None:
    # The whole point of the sensor: a firmware version the bar reports later
    # (e.g. a silently-applied OTA) is reflected without reopening the LG app.
    await _setup(hass)
    sensor = _entity_id(hass, "sensor", "firmware_version")
    assert hass.states.get(sensor).state == "2603231"

    client = fake_client.instances[0]
    # Replace the whole nested dict (BAR_STATE's copy is shallow) so the fixture
    # isn't mutated across tests.
    client.state[MSG_UPDATE]["o_system_ver"] = {
        "s_main": "2700000",
        "s_micom": "2606101",
        "s_c4a": "1.68.cast_20240607",
    }
    client.request_all()
    await _wait_for_state(hass, sensor, "2700000")


async def test_firmware_sensors_only_for_reported_versions(
    hass: HomeAssistant, fake_client
) -> None:
    # A bar that reports only some of the three versions gets only those sensors.
    saved = BAR_STATE[MSG_UPDATE]["o_system_ver"]
    BAR_STATE[MSG_UPDATE]["o_system_ver"] = {"s_main": "2603231"}
    try:
        await _setup(hass)
        assert _entity_id(hass, "sensor", "firmware_version") is not None
        assert _entity_id(hass, "sensor", "micom_version") is None
        assert _entity_id(hass, "sensor", "cast_version") is None
    finally:
        BAR_STATE[MSG_UPDATE]["o_system_ver"] = saved
