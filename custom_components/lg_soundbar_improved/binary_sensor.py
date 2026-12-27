"""Read-only status sensors: Spotify Connect, WOWCAST link, room calibration.

These are things the LG app shows but can't be *controlled* over the local
protocol — the bar only reports their state (pushed in real time), so they're
exposed as binary sensors, not switches.
"""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LGSoundbarConfigEntry
from .coordinator import LGSoundbarCoordinator
from .entity import LGSoundbarEntity


@dataclass(frozen=True, kw_only=True)
class BinarySpec:
    """Describes one read-only boolean the bar reports."""

    key: str
    translation_key: str
    icon: str | None = None
    device_class: BinarySensorDeviceClass | None = None
    entity_category: EntityCategory | None = None
    # Only create the entity when this capability key is truthy (if set).
    requires: str | None = None


BINARY_SPECS: tuple[BinarySpec, ...] = (
    # Streaming to the bar over Spotify Connect (b_spotify_connect). The separate
    # b_support_spotify flag only says the bar *can* do it, so key on the live one.
    BinarySpec(
        key="b_spotify_connect",
        translation_key="spotify_connect",
        icon="mdi:spotify",
        device_class=BinarySensorDeviceClass.RUNNING,
    ),
    # LG WOWCAST wireless TV<->bar audio link (b_wow_connect). Useful to see
    # whether TV audio is coming over WOWCAST rather than HDMI eARC/optical.
    BinarySpec(
        key="b_wow_connect",
        translation_key="wowcast",
        icon="mdi:cast-audio",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    # AI Room Calibration applied (b_avsmrm_status). Only on bars that support it
    # (b_support_avsmrm). Running the calibration itself plays test tones and is
    # left to the LG app; this only reflects whether it's active.
    BinarySpec(
        key="b_avsmrm_status",
        translation_key="room_calibration",
        icon="mdi:tune",
        entity_category=EntityCategory.DIAGNOSTIC,
        requires="b_support_avsmrm",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LGSoundbarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create a binary sensor for each status field the bar reports."""
    coordinator = entry.runtime_data
    data = coordinator.data or {}
    async_add_entities(
        LGSoundbarBinary(coordinator, spec)
        for spec in BINARY_SPECS
        if spec.key in data and (spec.requires is None or data.get(spec.requires))
    )


class LGSoundbarBinary(LGSoundbarEntity, BinarySensorEntity):
    """A boolean status the bar reports but doesn't let us change."""

    def __init__(self, coordinator: LGSoundbarCoordinator, spec: BinarySpec) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._attr_translation_key = spec.translation_key
        self._attr_icon = spec.icon
        self._attr_device_class = spec.device_class
        self._attr_entity_category = spec.entity_category
        self._attr_unique_id = f"{coordinator.unique_id}_{spec.key}"

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data or {}
        value = data.get(self._spec.key)
        return None if value is None else bool(value)
