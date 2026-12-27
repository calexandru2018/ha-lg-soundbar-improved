"""The LG Soundbar Improved integration (local control over TCP 9741)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import CONF_HOST, DEFAULT_NAME
from .coordinator import LGSoundbarCoordinator

PLATFORMS: list[Platform] = [
    Platform.MEDIA_PLAYER,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

type LGSoundbarConfigEntry = ConfigEntry[LGSoundbarCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: LGSoundbarConfigEntry) -> bool:
    """Set up a soundbar from a config entry."""
    host: str = entry.data[CONF_HOST]
    name: str = entry.data.get(CONF_NAME, DEFAULT_NAME)
    unique_id = entry.unique_id or host

    coordinator = LGSoundbarCoordinator(hass, entry, host, name, unique_id)

    # Populate the cache (levels, bounds, sources) before creating entities:
    # which entities exist and their ranges depend on what the bar reports. If
    # it can't be reached, let HA retry setup later (ConfigEntryNotReady)
    # rather than coming up with a partial set of entities.
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryNotReady:
        await coordinator.async_shutdown()
        raise

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LGSoundbarConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
    return unloaded


async def _async_reload_entry(
    hass: HomeAssistant, entry: LGSoundbarConfigEntry
) -> None:
    """Reload when options (e.g. scan interval) change."""
    await hass.config_entries.async_reload(entry.entry_id)
