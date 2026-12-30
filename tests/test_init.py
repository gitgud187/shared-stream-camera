from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er

from .conftest import SHARED, SOURCE, FakeGo2rtc, setup

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry


async def test_unload(hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc) -> None:
    await setup(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_a_missing_source_is_an_error(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    er.async_get(hass).async_remove(SOURCE)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.reason == "The source camera no longer exists"


async def test_follows_a_rename_of_the_source(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    er.async_get(hass).async_update_entity(SOURCE, new_entity_id="camera.p3c")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data == "camera.p3c"
    assert hass.states.get(SHARED) is not None


async def test_other_registry_changes_do_not_reload(
    hass: HomeAssistant, entry: MockConfigEntry, go2rtc: FakeGo2rtc
) -> None:
    await setup(hass, entry)
    er.async_get(hass).async_update_entity(SOURCE, icon="mdi:printer-3d")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(go2rtc.sources) == 1
