"""Read-only sensor: the decoded format of the current audio (the PCM/Dolby chip)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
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


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LGSoundbarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the content-format sensor if the bar reports it."""
    coordinator = entry.runtime_data
    data = coordinator.data or {}
    entities: list[SensorEntity] = []
    if CONTENT_FORMAT_KEY in data:
        entities.append(LGSoundbarContentFormat(coordinator))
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
        # source is decoding it can be blank — report nothing rather than "".
        value = str(raw).strip()
        return value or None
