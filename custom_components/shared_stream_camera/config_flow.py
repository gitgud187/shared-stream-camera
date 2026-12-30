"""Config flow: pick the camera to share."""

from __future__ import annotations

from typing import Any, override

import probatio
from homeassistant.components.camera import DOMAIN as CAMERA_DOMAIN
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

from .const import CONF_SOURCE, DOMAIN

USER_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_SOURCE): selector.EntitySelector(
            selector.EntitySelectorConfig(
                filter=selector.EntityWithDeviceFilterSelectorConfig(
                    domain=CAMERA_DOMAIN,
                    supported_features=["camera.CameraEntityFeature.STREAM"],
                )
            )
        ),
    }
)


class SharedStreamConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create one shared camera per source camera."""

    VERSION = 1

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the source camera."""
        errors: dict[str, str] = {}
        if user_input is not None:
            entity_id: str = user_input[CONF_SOURCE]
            registry_entry = er.async_get(self.hass).async_get(entity_id)
            if registry_entry is not None and registry_entry.platform == DOMAIN:
                errors[CONF_SOURCE] = "already_shared"
            else:
                # The registry id survives a rename of the camera.
                source = registry_entry.id if registry_entry is not None else entity_id
                await self.async_set_unique_id(source)
                self._abort_if_unique_id_configured()
                state = self.hass.states.get(entity_id)
                name = state.name if state is not None else entity_id
                return self.async_create_entry(title=f"{name} shared", data={CONF_SOURCE: source})
        return self.async_show_form(step_id="user", data_schema=USER_SCHEMA, errors=errors)
