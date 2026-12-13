"""Number entity to configure the Anova Nano cooking timer."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AnovaNanoConfigEntry
from .const import MAX_TIMER_MINUTES
from .coordinator import AnovaNanoCoordinator
from .entity import AnovaNanoEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnovaNanoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Anova Nano timer number."""
    coordinator: AnovaNanoCoordinator = hass.data[entry.domain][entry.entry_id]
    async_add_entities([AnovaNanoTimerNumber(coordinator)])


class AnovaNanoTimerNumber(AnovaNanoEntity, NumberEntity):
    """Cooking timer duration in minutes (0 disables the timer)."""

    _attr_translation_key = "cook_timer"
    _attr_native_min_value = 0
    _attr_native_max_value = MAX_TIMER_MINUTES
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:timer-outline"

    def __init__(self, coordinator: AnovaNanoCoordinator) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator, "cook_timer")

    @property
    def native_value(self) -> float | None:
        """Return the currently configured timer duration."""
        return self.coordinator.data.timer_minutes

    async def async_set_native_value(self, value: float) -> None:
        """Set the cooking timer."""
        await self.coordinator.async_execute(
            self.coordinator.client.set_timer, int(value)
        )
