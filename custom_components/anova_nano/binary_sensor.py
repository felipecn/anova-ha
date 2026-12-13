"""Binary sensor entities for the Anova Nano."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AnovaNanoConfigEntry
from .const import (
    ALERT_HEATER_OVER_TEMP,
    ALERT_MOTOR_STUCK,
    ALERT_TRIAC_OVER_TEMP,
    ALERT_WATER_LEAK,
    ALERT_WATER_LOW,
)
from .coordinator import AnovaNanoCoordinator, AnovaNanoData
from .entity import AnovaNanoEntity


@dataclass(frozen=True, kw_only=True)
class AnovaNanoBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Description of an Anova Nano binary sensor."""

    value_fn: Callable[[AnovaNanoData], bool]


BINARY_SENSORS: tuple[AnovaNanoBinarySensorEntityDescription, ...] = (
    AnovaNanoBinarySensorEntityDescription(
        key="running",
        translation_key="running",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=lambda data: data.is_cooking,
    ),
    AnovaNanoBinarySensorEntityDescription(
        key="water_low",
        translation_key="water_low",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda data: bool(data.water_low_sensor)
        or bool(data.alerts & ALERT_WATER_LOW),
    ),
    AnovaNanoBinarySensorEntityDescription(
        key="water_leak",
        translation_key="water_leak",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda data: bool(data.water_leak_sensor)
        or bool(data.alerts & ALERT_WATER_LEAK),
    ),
    AnovaNanoBinarySensorEntityDescription(
        key="motor_stuck",
        translation_key="motor_stuck",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: bool(data.alerts & ALERT_MOTOR_STUCK),
    ),
    AnovaNanoBinarySensorEntityDescription(
        key="heater_over_temp",
        translation_key="heater_over_temp",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: bool(data.alerts & ALERT_HEATER_OVER_TEMP),
    ),
    AnovaNanoBinarySensorEntityDescription(
        key="triac_over_temp",
        translation_key="triac_over_temp",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: bool(data.alerts & ALERT_TRIAC_OVER_TEMP),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnovaNanoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Anova Nano binary sensors."""
    coordinator: AnovaNanoCoordinator = hass.data[entry.domain][entry.entry_id]
    async_add_entities(
        AnovaNanoBinarySensor(coordinator, description)
        for description in BINARY_SENSORS
    )


class AnovaNanoBinarySensor(AnovaNanoEntity, BinarySensorEntity):
    """An Anova Nano binary sensor."""

    entity_description: AnovaNanoBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: AnovaNanoCoordinator,
        description: AnovaNanoBinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        """Return True when the condition is active."""
        return self.entity_description.value_fn(self.coordinator.data)
