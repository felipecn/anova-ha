"""Support for Anova Nano sous vide cookers over Bluetooth LE."""

from __future__ import annotations

import logging

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .client import AnovaNanoClient
from .const import DOMAIN
from .coordinator import AnovaNanoCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.WATER_HEATER,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
]

type AnovaNanoConfigEntry = ConfigEntry


async def async_setup_entry(hass: HomeAssistant, entry: AnovaNanoConfigEntry) -> bool:
    """Set up Anova Nano from a config entry."""
    address: str = entry.data[CONF_ADDRESS]
    ble_device = bluetooth.async_ble_device_from_address(
        hass, address, connectable=True
    )
    if ble_device is None:
        raise ConfigEntryNotReady(
            f"Anova Nano with address {address} not found; make sure it is "
            "powered on, in Bluetooth range and not connected to the Anova app"
        )

    client = AnovaNanoClient(ble_device, entry.title)
    coordinator = AnovaNanoCoordinator(hass, client, entry)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AnovaNanoConfigEntry) -> bool:
    """Unload an Anova Nano config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator: AnovaNanoCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.client.disconnect()
    return unload_ok
