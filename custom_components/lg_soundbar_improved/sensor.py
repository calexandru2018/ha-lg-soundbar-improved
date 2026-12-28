"""Read-only sensors: audio format, room-calibration state and firmware versions."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LGSoundbarConfigEntry
from .coordinator import LGSoundbarCoordinator
from .entity import LGSoundbarEntity

# The bar reports the decoded format of whatever it's currently playing in
# ``s_audio_source`` (SPK_LIST_VIEW_INFO) — e.g. " PCM ", "Dolby Digital",
# "Dolby Atmos", "DTS". It's the small format chip shown under the sound mode in
# the LG app, and it changes with the incoming stream (pushed in real time).
CONTENT_FORMAT_KEY = "s_audio_source"

# AI Room Calibration state machine (``i_calibration_status``), captured live on
# an S80TR: 0 idle/not calibrated -> 1 measuring (bar plays test sweeps and
# records with its own mics) -> 2 processing -> 3 calibrated (persists). The live
# progress (0-100) arrives in CALIBRATION_VIEW_INFO's ``i_progress`` while it runs.
CALIBRATION_KEY = "i_calibration_status"
CALIBRATION_PROGRESS_KEY = "i_progress"
CALIBRATION_STATES: dict[int, str] = {
    0: "not_calibrated",
    1: "measuring",
    2: "processing",
    3: "calibrated",
}

# Firmware report (UPDATE_VIEW_INFO -> ``o_system_ver``): the bar's software
# versions, the same ones the LG app shows under "Software Version". ``s_main`` is
# the main firmware (also surfaced as the device's Firmware field); ``s_micom``
# is the microcontroller firmware and ``s_c4a`` the Google Cast build. Each is
# exposed as its own diagnostic sensor.
SYSTEM_VER_KEY = "o_system_ver"
# subkey -> (unique_id suffix / translation key, icon)
SYSTEM_VER_SENSORS: dict[str, tuple[str, str]] = {
    "s_main": ("firmware_version", "mdi:chip"),
    "s_micom": ("micom_version", "mdi:chip"),
    "s_c4a": ("cast_version", "mdi:cast"),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LGSoundbarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the read-only sensors the bar reports."""
    coordinator = entry.runtime_data
    data = coordinator.data or {}
    entities: list[SensorEntity] = []
    if CONTENT_FORMAT_KEY in data:
        entities.append(LGSoundbarContentFormat(coordinator))
    if CALIBRATION_KEY in data:
        entities.append(LGSoundbarCalibrationStatus(coordinator))
    system_ver = data.get(SYSTEM_VER_KEY)
    if isinstance(system_ver, dict):
        for subkey, (slug, icon) in SYSTEM_VER_SENSORS.items():
            if system_ver.get(subkey):
                entities.append(
                    LGSoundbarSystemVersion(coordinator, subkey, slug, icon)
                )
    async_add_entities(entities)


class LGSoundbarContentFormat(LGSoundbarEntity, SensorEntity):
    """The decoded format of the current audio source (PCM, Dolby, DTS, ...)."""

    _attr_translation_key = "content_format"
    _attr_icon = "mdi:surround-sound"

    def __init__(self, coordinator: LGSoundbarCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_id}_content_format"

    @property
    def native_value(self) -> str | None:
        data: dict[str, Any] = self.coordinator.data or {}
        raw = data.get(CONTENT_FORMAT_KEY)
        if raw is None:
            return None
        # The bar pads the value with spaces (" PCM "); normalise it. When no
        # source is decoding it reports "NO SIGNAL" — leave that as-is.
        value = str(raw).strip()
        return value or None


class LGSoundbarCalibrationStatus(LGSoundbarEntity, SensorEntity):
    """AI Room Calibration state (idle / measuring / processing / calibrated)."""

    _attr_translation_key = "calibration_status"
    _attr_icon = "mdi:tune"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(CALIBRATION_STATES.values())

    def __init__(self, coordinator: LGSoundbarCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_id}_calibration_status"

    @property
    def native_value(self) -> str | None:
        data: dict[str, Any] = self.coordinator.data or {}
        raw = data.get(CALIBRATION_KEY)
        if raw is None:
            return None
        return CALIBRATION_STATES.get(int(raw))

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        # Live progress (0-100) is pushed in CALIBRATION_VIEW_INFO only while a
        # measurement runs. The merged cache keeps the last value afterwards (and
        # i_progress is shared with firmware-update messages), so only surface it
        # while calibration is actually measuring/processing.
        data: dict[str, Any] = self.coordinator.data or {}
        raw = data.get(CALIBRATION_KEY)
        progress = data.get(CALIBRATION_PROGRESS_KEY)
        if progress is None or raw not in (1, 2):
            return None
        return {"progress": progress}


class LGSoundbarSystemVersion(LGSoundbarEntity, SensorEntity):
    """One of the bar's software versions (main / micom / Google Cast)."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: LGSoundbarCoordinator,
        subkey: str,
        slug: str,
        icon: str,
    ) -> None:
        super().__init__(coordinator)
        self._subkey = subkey
        self._attr_translation_key = slug
        self._attr_icon = icon
        self._attr_unique_id = f"{coordinator.unique_id}_{slug}"

    @property
    def native_value(self) -> str | None:
        data: dict[str, Any] = self.coordinator.data or {}
        system_ver = data.get(SYSTEM_VER_KEY)
        if not isinstance(system_ver, dict):
            return None
        return system_ver.get(self._subkey) or None
