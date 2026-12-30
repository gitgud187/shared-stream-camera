from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.camera import StreamType, async_get_image, get_camera_from_entity_id
from homeassistant.const import STATE_UNAVAILABLE

from .conftest import DEVICE_URL, SHARED, SOURCE, FakeGo2rtc, setup

if TYPE_CHECKING:
    import pytest
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry


async def test_offers_webrtc_and_hls(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    camera = get_camera_from_entity_id(hass, SHARED)
    assert camera.camera_capabilities.frontend_stream_types == {StreamType.HLS, StreamType.WEB_RTC}


async def test_go2rtc_knows_the_stream_before_anyone_watches(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    assert go2rtc.sources == [DEVICE_URL]


async def test_hls_reads_the_local_copy_and_never_the_device(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    camera = get_camera_from_entity_id(hass, SHARED)
    stream = await camera.async_create_stream()
    assert stream is not None
    identifier = f"shared_stream_camera_{entry.entry_id}"
    assert stream.source == f"rtsp://127.0.0.1:18554/{identifier}?video"
    assert stream.pyav_options["use_wallclock_as_timestamps"] == "1"


async def test_every_hls_viewer_registers_the_stream_again(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    camera = get_camera_from_entity_id(hass, SHARED)
    first = await camera.async_create_stream()
    assert await camera.async_create_stream() is first
    assert len(go2rtc.sources) == 3


async def test_no_hls_when_go2rtc_cannot_open_the_stream(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    go2rtc: FakeGo2rtc,
    caplog: pytest.LogCaptureFixture,
) -> None:
    go2rtc.fails = True
    await setup(hass, entry)
    camera = get_camera_from_entity_id(hass, SHARED)
    assert await camera.async_create_stream() is None
    assert f"go2rtc can't open the stream of {SOURCE}: no answer" in caplog.text
    assert "secret" not in caplog.text


async def test_no_hls_without_go2rtc(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await setup(hass, entry)
    assert await get_camera_from_entity_id(hass, SHARED).async_create_stream() is None


async def test_stills_come_from_go2rtc(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    assert (await async_get_image(hass, SHARED)).content == b"still"


async def test_follows_the_source_camera(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    state = hass.states.get(SOURCE)
    assert state is not None
    source_camera = get_camera_from_entity_id(hass, SOURCE)

    source_camera._attr_available = False
    source_camera._attr_is_on = False
    hass.states.async_set(SOURCE, STATE_UNAVAILABLE)
    await hass.async_block_till_done(wait_background_tasks=True)
    shared = hass.states.get(SHARED)
    assert shared is not None
    assert shared.state == STATE_UNAVAILABLE
    camera = get_camera_from_entity_id(hass, SHARED)
    assert await camera.stream_source() is None
    assert camera.webrtc_provider is None

    source_camera._attr_is_on = True
    hass.states.async_set(SOURCE, state.state, state.attributes)
    await hass.async_block_till_done(wait_background_tasks=True)
    shared = hass.states.get(SHARED)
    assert shared is not None
    assert shared.state != STATE_UNAVAILABLE
    assert go2rtc.sources == [DEVICE_URL, DEVICE_URL]


async def test_an_attribute_change_of_the_source_does_not_reconnect(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    state = hass.states.get(SOURCE)
    assert state is not None
    hass.states.async_set(SOURCE, state.state, {**state.attributes, "extra": 1})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(go2rtc.sources) == 1
