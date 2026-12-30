"""A fake source camera, and a fake go2rtc registered as the WebRTC provider."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, override
from unittest.mock import patch

import pytest
from homeassistant.components.camera import (
    Camera,
    CameraEntityFeature,
    CameraWebRTCProvider,
    async_register_webrtc_provider,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.shared_stream_camera.const import CONF_SOURCE, DOMAIN

if TYPE_CHECKING:
    from collections.abc import Generator

    from homeassistant.components.camera import WebRTCSendMessage
    from homeassistant.core import HomeAssistant
    from webrtc_models import RTCIceCandidateInit

SOURCE = "camera.printer"
SHARED = "camera.printer_shared"
DEVICE_URL = "rtsps://user:secret@192.0.2.1:322/live"


class FakeGo2rtc(CameraWebRTCProvider):
    """Records what it is asked to register."""

    def __init__(self) -> None:
        self.sources: list[str | None] = []
        self.error: Exception | None = None
        self.active = 0
        self.most_active = 0

    @property
    @override
    def domain(self) -> str:
        return "go2rtc"

    @override
    def async_is_supported(self, stream_source: str) -> bool:
        return stream_source.startswith("rtsps:")

    @override
    async def async_handle_async_webrtc_offer(
        self, camera: Camera, offer_sdp: str, session_id: str, send_message: WebRTCSendMessage
    ) -> None:
        raise NotImplementedError

    @override
    async def async_on_webrtc_candidate(
        self, session_id: str, candidate: RTCIceCandidateInit
    ) -> None:
        raise NotImplementedError

    @override
    async def async_get_image(
        self, camera: Camera, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        if self.error is not None:
            raise self.error
        self.active += 1
        self.most_active = max(self.most_active, self.active)
        await asyncio.sleep(0)
        self.active -= 1
        self.sources.append(await camera.stream_source())
        return b"still"


class SourceCamera(Camera):
    """The camera of a device that copes badly with several viewers."""

    _attr_supported_features = CameraEntityFeature.STREAM
    _attr_name = "Printer"
    _attr_unique_id = "printer"

    @override
    async def stream_source(self) -> str:
        return DEVICE_URL


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let Home Assistant load the integration from custom_components."""


@pytest.fixture(autouse=True)
def no_go2rtc_binary() -> Generator[None]:
    """Keep the real go2rtc from starting."""
    with (
        patch("homeassistant.components.go2rtc.async_setup", return_value=True),
        patch("homeassistant.components.go2rtc.async_setup_entry", return_value=True),
    ):
        yield


@pytest.fixture
async def source(hass: HomeAssistant) -> SourceCamera:
    """Add the source camera."""
    assert await async_setup_component(hass, "camera", {})
    assert await async_setup_component(hass, "stream", {})
    camera = SourceCamera()
    await hass.data["camera"].async_add_entities([camera])
    await hass.async_block_till_done()
    return camera


@pytest.fixture
async def go2rtc(hass: HomeAssistant, source: SourceCamera) -> FakeGo2rtc:
    """Register the fake go2rtc."""
    provider = FakeGo2rtc()
    async_register_webrtc_provider(hass, provider)
    await hass.async_block_till_done()
    return provider


@pytest.fixture
def entry(hass: HomeAssistant, source: SourceCamera) -> MockConfigEntry:
    """Return a config entry that shares the source camera."""
    registry_entry = er.async_get(hass).async_get(SOURCE)
    assert registry_entry is not None
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Printer shared",
        data={CONF_SOURCE: registry_entry.id},
        unique_id=registry_entry.id,
    )
    entry.add_to_hass(hass)
    return entry


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set the config entry up."""
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
