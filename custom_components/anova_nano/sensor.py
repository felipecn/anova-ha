"""Sensor entities for the Anova Nano."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AnovaNanoConfigEntry
from .coordinator import AnovaNanoCoordinator, AnovaNanoData
from .entity import AnovaNanoEntity


@dataclass(frozen=True, kw_only=True)
class AnovaNanoSensorEntityDescription(SensorEntityDescription):
    """Description of an Anova Nano sensor."""

    value_fn: Callable[[AnovaNanoData], float | int | str | None]
    temperature: bool = False


SENSORS: tuple[AnovaNanoSensorEntityDescription, ...] = (
    AnovaNanoSensorEntityDescription(
        key="water_temp",
        translation_key="water_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.water_temp,
        temperature=True,
    ),
    AnovaNanoSensorEntityDescription(
        key="target_temp",
        translation_key="target_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.setpoint,
        temperature=True,
    ),
    AnovaNanoSensorEntityDescription(
        key="timer",
        translation_key="timer",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda data: data.timer_minutes,
    ),
    AnovaNanoSensorEntityDescription(
        key="motor_speed",
        translation_key="motor_speed",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:fan",
        value_fn=lambda data: data.motor_speed,
    ),
    AnovaNanoSensorEntityDescription(
        key="heater_temp",
        translation_key="heater_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.heater_temp,
        temperature=True,
    ),
    AnovaNanoSensorEntityDescription(
        key="triac_temp",
        translation_key="triac_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.triac_temp,
        temperature=True,
    ),
    AnovaNanoSensorEntityDescription(
        key="firmware",
        translation_key="firmware",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:chip",
        value_fn=lambda data: data.firmware.tag_id if data.firmware else None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnovaNanoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Anova Nano sensors."""
    coordinator: AnovaNanoCoordinator = hass.data[entry.domain][entry.entry_id]
    async_add_entities(
        AnovaNanoSensor(coordinator, description) for description in SENSORS
    )


class AnovaNanoSensor(AnovaNanoEntity, SensorEntity):
    """An Anova Nano sensor."""

    entity_description: AnovaNanoSensorEntityDescription

    def __init__(
        self,
        coordinator: AnovaNanoCoordinator,
        description: AnovaNanoSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Return the unit reported by the device for temperature sensors."""
        if self.entity_description.temperature:
            if self.coordinator.data.is_celsius:
                return UnitOfTemperature.CELSIUS
            return UnitOfTemperature.FAHRENHEIT
        return self.entity_description.native_unit_of_measurement

    @property
    def native_value(self) -> float | int | str | None:
        """Return the sensor value."""
        return self.entity_description.value_fn(self.coordinator.data)
