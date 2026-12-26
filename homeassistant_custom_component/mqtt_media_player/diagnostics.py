"""Diagnostics for the MQTT Media Player component."""
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .media_player import MqttMediaPlayer


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Describe all the media players."""
    return {
        "media_players": [
            describe_player(hass, topic, player)
            for topic, player in entry.runtime_data.items()
        ]
    }


async def async_get_device_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry, device: dr.DeviceEntry
) -> dict[str, Any]:
    """Describe the media players of one device."""
    return {
        "media_players": [
            describe_player(hass, topic, player)
            for topic, player in entry.runtime_data.items()
            if player.device_entry and player.device_entry.id == device.id
        ]
    }


def describe_player(
    hass: HomeAssistant, discovery_topic: str, player: MqttMediaPlayer
) -> dict[str, Any]:
    """Give what the driver published for a player, and its state in Home Assistant."""
    state = hass.states.get(player.entity_id)
    return {
        "entity_id": player.entity_id,
        "discovery_topic": discovery_topic,
        "discovery_config": player.discovery_config,
        "state": state.as_dict() if state else None,
    }
