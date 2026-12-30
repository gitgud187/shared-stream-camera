from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er

from custom_components.shared_stream_camera.const import CONF_SOURCE, DOMAIN

from .conftest import SHARED, SOURCE, FakeGo2rtc, SourceCamera, setup

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigFlowResult
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry


async def submit(hass: HomeAssistant, entity_id: str) -> ConfigFlowResult:
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert form["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_SOURCE: entity_id}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def test_creates_an_entry_that_survives_a_rename(
    hass: HomeAssistant, source: SourceCamera, go2rtc: FakeGo2rtc
) -> None:
    result = await submit(hass, SOURCE)
    registry_entry = er.async_get(hass).async_get(SOURCE)
    assert registry_entry is not None
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Printer shared"
    assert result["data"] == {CONF_SOURCE: registry_entry.id}


async def test_accepts_a_camera_without_registry_entry(
    hass: HomeAssistant, source: SourceCamera
) -> None:
    hass.states.async_set("camera.yaml", "idle", {"friendly_name": "Yaml", "supported_features": 2})
    result = await submit(hass, "camera.yaml")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_SOURCE: "camera.yaml"}


async def test_refuses_a_second_share(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    result = await submit(hass, SOURCE)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_refuses_to_share_a_shared_camera(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    result = await submit(hass, SHARED)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_SOURCE: "already_shared"}
