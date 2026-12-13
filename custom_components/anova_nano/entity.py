"""Base entity for the Anova Nano integration."""

from __future__ import annotations

from homeassistant.const import CONNECTION_BLUETOOTH
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEFAULT_NAME, DOMAIN, MANUFACTURER, MODEL
from .coordinator import AnovaNanoCoordinator


class AnovaNanoEntity(CoordinatorEntity[AnovaNanoCoordinator]):
    """Common base for all Anova Nano entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: AnovaNanoCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_{key}"
        firmware = coordinator.data.firmware if coordinator.data else None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.address)},
            connections={(CONNECTION_BLUETOOTH, coordinator.address)},
            name=coordinator.entry.title or DEFAULT_NAME,
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=firmware.tag_id if firmware and firmware.tag_id else None,
        )
