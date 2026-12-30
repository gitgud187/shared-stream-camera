"""
The shared camera.

Home Assistant's player starts WebRTC and HLS together. For an ordinary camera each fetches the
video from the device itself: WebRTC through go2rtc, HLS through the stream component. Here only
go2rtc connects to the device, and HLS reads go2rtc's local copy:

    WebRTC ----------> go2rtc ---> device
    HLS ---> stream ---^
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, override

from homeassistant.components.camera import (
    Camera,
    CameraEntityFeature,
    DynamicStreamSettings,
    async_get_stream_source,
    get_dynamic_camera_stream_settings,
)
from homeassistant.components.go2rtc.util import get_camera_identifier
from homeassistant.components.stream import (
    CONF_RTSP_TRANSPORT,
    CONF_USE_WALLCLOCK_AS_TIMESTAMPS,
)
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event

from .const import GO2RTC_RTSP_URL

if TYPE_CHECKING:
    from homeassistant.components.stream import Stream
    from homeassistant.core import Event, EventStateChangedData, HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import SharedStreamConfigEntry

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 - the platform interface passes it
    entry: SharedStreamConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the shared camera."""
    async_add_entities([SharedStreamCamera(entry)])


class SharedStreamCamera(Camera):
    """Shows another camera over a single connection to its device."""

    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(self, entry: SharedStreamConfigEntry) -> None:
        """Take the name and the source camera from the config entry."""
        super().__init__()
        self._entry = entry
        self._source = entry.runtime_data
        self._attr_name = entry.title
        self._attr_unique_id = entry.entry_id
        # go2rtc passes the device's timestamps on, and some devices make them jump by hours.
        self.stream_options[CONF_USE_WALLCLOCK_AS_TIMESTAMPS] = True
        # go2rtc serves its copy over TCP only.
        self.stream_options[CONF_RTSP_TRANSPORT] = "tcp"
        self._register_lock = asyncio.Lock()

    @property
    @override
    def available(self) -> bool:
        """Follow the source camera."""
        state = self.hass.states.get(self._source)
        return state is not None and state.state != STATE_UNAVAILABLE

    @property
    @override
    def use_stream_for_stills(self) -> bool:
        """Take stills from go2rtc, which shares its connection."""
        return True

    @override
    async def async_added_to_hass(self) -> None:
        """Follow the source camera's availability."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_state_change_event(self.hass, self._source, self._source_changed)
        )

    @callback
    def _source_changed(self, event: Event[EventStateChangedData]) -> None:
        """Look for a WebRTC provider again when the source camera comes or goes."""
        old, new = event.data["old_state"], event.data["new_state"]
        was_available = old is not None and old.state != STATE_UNAVAILABLE
        is_available = new is not None and new.state != STATE_UNAVAILABLE
        if was_available != is_available:
            self.async_write_ha_state()
            self._entry.async_create_task(self.hass, self.async_refresh_providers())

    @override
    async def stream_source(self) -> str | None:
        """Return the device's own address, for go2rtc."""
        try:
            return await async_get_stream_source(self.hass, self._source)
        except HomeAssistantError:
            return None

    @override
    async def async_refresh_providers(self, *, write_state: bool = True) -> None:
        """Register the stream as soon as go2rtc is chosen, before anyone watches."""
        previous = self.webrtc_provider
        await super().async_refresh_providers(write_state=write_state)
        if self.webrtc_provider is not None and self.webrtc_provider is not previous:
            # The player asks for both formats at once. If go2rtc didn't know the stream yet,
            # both requests would add it, and the second would open another connection.
            self._entry.async_create_background_task(
                self.hass, self._async_register_stream(), f"register {self.entity_id} in go2rtc"
            )

    async def _async_register_stream(self) -> bool:
        """
        Make go2rtc know the stream, and return whether it does.

        Asking for a still is the public call that does it. It is repeated for every HLS viewer,
        because go2rtc forgets its streams when it restarts. The lock keeps two calls from both
        finding the stream missing and adding it twice.
        """
        async with self._register_lock:
            if self.webrtc_provider is None:
                return False
            try:
                await self.webrtc_provider.async_get_image(self)
            except (HomeAssistantError, TimeoutError) as err:
                _LOGGER.warning("go2rtc can't open the stream of %s: %r", self._source, err)
                return False
            return True

    @override
    async def async_create_stream(self) -> Stream | None:
        """Create the HLS stream from go2rtc's copy instead of the device."""
        if self.webrtc_provider is None:
            # The source had no address when we last looked, for example because it was off.
            await self.async_refresh_providers()
        if not await self._async_register_stream():
            return None
        stream = await super().async_create_stream()
        if stream is not None:
            stream.source = f"{GO2RTC_RTSP_URL}/{get_camera_identifier(self)}?video"
            # go2rtc has already rotated its copy, so HLS must not do it again.
            settings = await get_dynamic_camera_stream_settings(self.hass, self.entity_id)
            stream.dynamic_stream_settings = DynamicStreamSettings(
                preload_stream=settings.preload_stream
            )
        return stream
