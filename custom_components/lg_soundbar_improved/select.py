"""Selects: sound mode and input (controls) and display brightness (a setting)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LGSoundbarConfigEntry
from .coordinator import LGSoundbarCoordinator
from .entity import LGSoundbarEntity
from .names import (
    EQUALISERS,
    FUNCTIONS,
    current_sound_mode,
    current_source,
    find_index,
    sound_mode_options,
    source_options,
)
from .protocol import MSG_EQ, MSG_FUNC, MSG_SETTING

# Front-panel display brightness (i_back_light). Confirmed by app capture: the
# field is 0 at rest ("Auto brightness") and the app cycled it to 1 then 2.
DISPLAY_BRIGHTNESS_KEY = "i_back_light"
DISPLAY_BRIGHTNESS_OPTIONS: dict[int, str] = {
    0: "auto_brightness",
    1: "auto_off",
    2: "always_on",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LGSoundbarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create selects for the multi-option settings the bar reports."""
    coordinator = entry.runtime_data
    data = coordinator.data or {}
    entities: list[SelectEntity] = []
    if "ai_eq_list" in data:
        entities.append(LGSoundbarSoundMode(coordinator))
    if "ai_func_list" in data:
        entities.append(LGSoundbarInput(coordinator))
    if DISPLAY_BRIGHTNESS_KEY in data:
        entities.append(LGSoundbarDisplayBrightness(coordinator))
    async_add_entities(entities)


class LGSoundbarSoundMode(LGSoundbarEntity, SelectEntity):
    """Sound mode (equaliser), the same list as the media player's.

    No entity category: it's an everyday control, so Home Assistant shows it
    under Controls next to the media player, not under Configuration.
    """

    _attr_translation_key = "sound_mode"
    _attr_icon = "mdi:tune-variant"

    def __init__(self, coordinator: LGSoundbarCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_id}_sound_mode"

    @property
    def options(self) -> list[str]:
        return [name for _, name in sound_mode_options(self.coordinator.data or {})]

    @property
    def current_option(self) -> str | None:
        return current_sound_mode(self.coordinator.data or {})

    async def async_select_option(self, option: str) -> None:
        data = self.coordinator.data or {}
        idx = find_index(data, "ai_eq_list", EQUALISERS, "Mode", option)
        if idx is not None:
            await self.coordinator.async_set_key(MSG_EQ, "i_curr_eq", idx)


class LGSoundbarInput(LGSoundbarEntity, SelectEntity):
    """Input (function), the same list as the media player's sources."""

    _attr_translation_key = "input"
    _attr_icon = "mdi:import"

    def __init__(self, coordinator: LGSoundbarCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_id}_input"

    @property
    def options(self) -> list[str]:
        return [name for _, name in source_options(self.coordinator.data or {})]

    @property
    def current_option(self) -> str | None:
        return current_source(self.coordinator.data or {})

    async def async_select_option(self, option: str) -> None:
        data = self.coordinator.data or {}
        idx = find_index(data, "ai_func_list", FUNCTIONS, "Source", option)
        if idx is not None:
            await self.coordinator.async_set_key(MSG_FUNC, "i_curr_func", idx)


class LGSoundbarDisplayBrightness(LGSoundbarEntity, SelectEntity):
    """Front-panel display brightness mode."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "display_brightness"
    _attr_options = list(DISPLAY_BRIGHTNESS_OPTIONS.values())

    def __init__(self, coordinator: LGSoundbarCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_id}_{DISPLAY_BRIGHTNESS_KEY}"

    @property
    def current_option(self) -> str | None:
        data = self.coordinator.data or {}
        value = data.get(DISPLAY_BRIGHTNESS_KEY)
        return DISPLAY_BRIGHTNESS_OPTIONS.get(value) if value is not None else None

    async def async_select_option(self, option: str) -> None:
        for value, name in DISPLAY_BRIGHTNESS_OPTIONS.items():
            if name == option:
                await self.coordinator.async_set_key(
                    MSG_SETTING, DISPLAY_BRIGHTNESS_KEY, value
                )
                return
