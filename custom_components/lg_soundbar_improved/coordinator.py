"""Coordinator that owns the soundbar connection and merged state."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
from .protocol import LGSoundbarClient

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

_LOGGER = logging.getLogger(__name__)

# How long to wait after requesting state for the bar's responses to arrive.
RESPONSE_GRACE = 1.5


class LGSoundbarCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Maintains one connection per soundbar and a merged field cache.

    The soundbar both answers ``get`` requests and *pushes* updates whenever
    something changes (app, remote, front panel), so state stays live between
    polls. The periodic poll is only a safety-net resync.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        host: str,
        name: str,
        unique_id: str,
    ) -> None:
        scan = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=name,
            update_interval=timedelta(seconds=scan),
        )
        self.host = host
        self.device_name = name
        self.unique_id = unique_id
        self._scan_interval = scan
        self._client: LGSoundbarClient | None = None
        self._cache: dict[str, Any] = {}
        # Counts pushes/answers, so a poll can tell whether the bar replied.
        self._messages_received = 0

    async def _async_update_data(self) -> dict[str, Any]:
        if self._client is None:
            self._client = LGSoundbarClient(
                self.host,
                on_message=self._on_message_threadsafe,
                on_availability=self._on_availability_threadsafe,
                # Every poll gets an answer, so silence for a few polls means the
                # connection is dead (see protocol.py).
                read_timeout=max(3 * self._scan_interval, 90),
            )
            # Give the background socket a moment to come up so the first poll
            # returns data instead of waiting a whole interval.
            for _ in range(20):
                if self._client.available:
                    break
                await asyncio.sleep(0.25)

        if not self._client.available:
            raise UpdateFailed(f"Soundbar {self.host} not connected")

        received_before = self._messages_received
        try:
            await self.hass.async_add_executor_job(self._client.request_all)
        except ConnectionError as err:
            raise UpdateFailed(f"Soundbar {self.host} unreachable: {err}") from err

        # Let the push callback merge the responses that come back.
        await asyncio.sleep(RESPONSE_GRACE)

        # Without a reply the cache is only the last known state: don't present
        # it as current.
        if not self._cache or self._messages_received == received_before:
            raise UpdateFailed(f"No response from soundbar {self.host}")
        return dict(self._cache)

    # -- thread-safe bridges from the client's listener thread ---------------

    def _on_message_threadsafe(self, message: dict) -> None:
        self.hass.loop.call_soon_threadsafe(self._handle_message, message)

    def _on_availability_threadsafe(self, available: bool) -> None:
        self.hass.loop.call_soon_threadsafe(self._handle_availability, available)

    @callback
    def _handle_message(self, message: dict) -> None:
        self._messages_received += 1
        data = message.get("data")
        if not isinstance(data, dict):
            return
        self._cache.update(data)
        self.async_set_updated_data(dict(self._cache))

    @callback
    def _handle_availability(self, available: bool) -> None:
        if not available:
            # Mark the entities unavailable now instead of keeping the last
            # known state until the next poll; the next push restores them.
            self.async_set_update_error(
                UpdateFailed(f"Lost connection to soundbar {self.host}")
            )
            return
        # On (re)connect, ask for a fresh snapshot.
        if self._client is not None:
            self.hass.async_add_executor_job(self._request_all_quietly)

    def _request_all_quietly(self) -> None:
        """Fire-and-forget refresh; a failure here is already handled by the client."""
        client = self._client
        if client is None:
            return
        try:
            client.request_all()
        except ConnectionError as err:
            _LOGGER.debug("%s: refresh after reconnect failed (%s)", self.host, err)

    # -- control -------------------------------------------------------------

    async def async_set_key(self, message: str, key: str, value: Any) -> None:
        """Write a single field and optimistically reflect it.

        The bar echoes the real value back via a push shortly after, so any
        device-side clamping/scaling self-corrects.
        """
        if self._client is None or not self._client.available:
            raise HomeAssistantError(f"Soundbar {self.host} is not connected")
        try:
            await self.hass.async_add_executor_job(
                self._client.set, message, {key: value}
            )
        except ConnectionError as err:
            raise HomeAssistantError(
                f"Could not send to soundbar {self.host}: {err}"
            ) from err
        self._cache[key] = value
        self.async_set_updated_data(dict(self._cache))

    async def async_shutdown(self) -> None:
        await super().async_shutdown()
        if self._client is not None:
            await self.hass.async_add_executor_job(self._client.close)
            self._client = None
