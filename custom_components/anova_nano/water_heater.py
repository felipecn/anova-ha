"""Water heater entity for the Anova Nano."""

from __future__ import annotations

from typing import Any

from homeassistant.components.water_heater import (
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AnovaNanoConfigEntry
from .const import MAX_TEMP_C, MAX_TEMP_F, MIN_TEMP_C, MIN_TEMP_F
from .coordinator import AnovaNanoCoordinator
from .entity import AnovaNanoEntity
from .protocol import unit_scale

OPERATION_OFF = "off"
OPERATION_COOKING = "cooking"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnovaNanoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Anova Nano water heater."""
    coordinator: AnovaNanoCoordinator = hass.data[entry.domain][entry.entry_id]
    async_add_entities([AnovaNanoWaterHeater(coordinator)])


class AnovaNanoWaterHeater(AnovaNanoEntity, WaterHeaterEntity):
    """Represents the Anova Nano as a water heater."""

    _attr_name = None
    _attr_operation_list = [OPERATION_OFF, OPERATION_COOKING]
    _attr_supported_features = (
        WaterHeaterEntityFeature.TARGET_TEMPERATURE
        | WaterHeaterEntityFeature.OPERATION_MODE
    )
    _attr_target_temperature_step = 0.5
    _attr_precision = 0.1
    _attr_icon = "mdi:pot-steam"

    def __init__(self, coordinator: AnovaNanoCoordinator) -> None:
        """Initialize the water heater."""
        super().__init__(coordinator, "water_heater")

    @property
    def temperature_unit(self) -> str:
        """Return the unit of measurement used by the device."""
        if self.coordinator.data.is_celsius:
            return UnitOfTemperature.CELSIUS
        return UnitOfTemperature.FAHRENHEIT

    @property
    def min_temp(self) -> float:
        """Return the minimum supported temperature."""
        return MIN_TEMP_C if self.coordinator.data.is_celsius else MIN_TEMP_F

    @property
    def max_temp(self) -> float:
        """Return the maximum supported temperature."""
        return MAX_TEMP_C if self.coordinator.data.is_celsius else MAX_TEMP_F

    @property
    def current_temperature(self) -> float | None:
        """Return the current water temperature."""
        return self.coordinator.data.water_temp

    @property
    def target_temperature(self) -> float | None:
        """Return the target temperature."""
        return self.coordinator.data.setpoint

    @property
    def current_operation(self) -> str:
        """Return the current operation mode."""
        return OPERATION_COOKING if self.coordinator.data.is_cooking else OPERATION_OFF

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the target temperature."""
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return
        if not self.min_temp <= temperature <= self.max_temp:
            raise HomeAssistantError(
                f"Temperature must be between {self.min_temp} and {self.max_temp}"
            )
        raw = round(temperature * unit_scale(self.coordinator.data.unit_raw))
        await self.coordinator.async_execute(self.coordinator.client.set_setpoint, raw)

    async def async_set_operation_mode(self, operation_mode: str) -> None:
        """Start or stop cooking."""
        if operation_mode == OPERATION_COOKING:
            await self.coordinator.async_execute(self.coordinator.client.start_cooking)
            self.coordinator.set_cooking_hint(True)
        elif operation_mode == OPERATION_OFF:
            await self.coordinator.async_execute(self.coordinator.client.stop_cooking)
            self.coordinator.set_cooking_hint(False)
        else:
            raise HomeAssistantError(f"Unsupported operation mode: {operation_mode}")
