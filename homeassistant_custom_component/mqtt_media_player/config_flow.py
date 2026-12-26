"""Config flow for the MQTT Media Player component."""
from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN

TITLE = "MQTT Media Player"


class MqttMediaPlayerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add the integration. There is nothing to configure: players are discovered."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for confirmation when added from the UI."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title=TITLE, data={})

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Take over the setup from configuration.yaml."""
        return self.async_create_entry(title=TITLE, data={})
