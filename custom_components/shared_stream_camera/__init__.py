"""Shared Stream Camera: every viewer of a camera shares one connection to the device."""

from __future__ import annotations

from typing import TYPE_CHECKING

import probatio
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_entity_registry_updated_event

from .const import CONF_SOURCE

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import Event, HomeAssistant

PLATFORMS = (Platform.CAMERA,)

type SharedStreamConfigEntry = ConfigEntry[str]
"""Its runtime data is the current entity id of the source camera."""


async def async_setup_entry(hass: HomeAssistant, entry: SharedStreamConfigEntry) -> bool:
    """Set up the shared camera for one source camera."""
    try:
        source = er.async_validate_entity_id(er.async_get(hass), entry.data[CONF_SOURCE])
    except probatio.Invalid as err:
        msg = "The source camera no longer exists"
        raise ConfigEntryError(msg) from err
    entry.runtime_data = source

    @callback
    def reload_when_renamed(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        if event.data["action"] == "update" and "entity_id" in event.data["changes"]:
            hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(
        async_track_entity_registry_updated_event(hass, source, reload_when_renamed)
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SharedStreamConfigEntry) -> bool:
    """Remove the shared camera."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
