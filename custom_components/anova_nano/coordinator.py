"""Data update coordinator for the Anova Nano."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from datetime import timedelta
import logging
from typing import Any, Awaitable, Callable, TypeVar

from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import AnovaNanoClient, AnovaNanoError
from .const import (
    ALERT_COOKING_STARTED,
    DOMAIN,
    SENSOR_HEATER_TEMP,
    SENSOR_MOTOR_SPEED,
    SENSOR_TRIAC_TEMP,
    SENSOR_WATER_LEAK,
    SENSOR_WATER_LOW,
    SENSOR_WATER_TEMP,
    UPDATE_INTERVAL_SECONDS,
)
from .protocol import (
    AsyncState,
    FirmwareInfo,
    SensorReading,
    unit_is_celsius,
    unit_scale,
)

_LOGGER = logging.getLogger(__name__)

_T = TypeVar("_T")


@dataclass(frozen=True)
class AnovaNanoData:
    """Snapshot of the device state."""

    unit_raw: int
    is_celsius: bool
    setpoint: float
    water_temp: float | None
    heater_temp: float | None
    triac_temp: float | None
    motor_speed: int | None
    water_low_sensor: bool | None
    water_leak_sensor: bool | None
    timer_minutes: int
    is_cooking: bool
    alerts: int
    firmware: FirmwareInfo | None


class AnovaNanoCoordinator(DataUpdateCoordinator[AnovaNanoData]):
    """Polls the Anova Nano and merges asynchronous notifications."""

    def __init__(
        self, hass: HomeAssistant, client: AnovaNanoClient, entry: ConfigEntry
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=UPDATE_INTERVAL_SECONDS),
        )
        self.client = client
        self.entry = entry
        self.address = client.address
        self._cooking_hint = False
        self._firmware: FirmwareInfo | None = None
        client.set_async_callback(self._handle_async_state)
        client.set_disconnect_callback(self._handle_disconnect)

    async def _async_update_data(self) -> AnovaNanoData:
        """Fetch the full device state."""
        ble_device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if ble_device is not None:
            self.client.set_ble_device(ble_device)

        try:
            if not self.client.is_connected:
                await self.client.connect()
            unit_raw = await self.client.get_temp_unit()
            setpoint_raw = await self.client.get_setpoint()
            sensors = await self.client.get_sensors()
            timer = await self.client.get_timer()
            if self._firmware is None:
                try:
                    self._firmware = await self.client.get_firmware_info()
                except (AnovaNanoError, BleakError, asyncio.TimeoutError):
                    _LOGGER.debug("Could not read firmware info", exc_info=True)
        except (AnovaNanoError, BleakError, asyncio.TimeoutError, EOFError) as err:
            raise UpdateFailed(f"Error communicating with Anova Nano: {err}") from err

        by_type: dict[int, SensorReading] = {s.sensor_type: s for s in sensors}

        def temp(sensor_type: int) -> float | None:
            reading = by_type.get(sensor_type)
            return reading.temperature if reading is not None else None

        def boolean(sensor_type: int) -> bool | None:
            reading = by_type.get(sensor_type)
            return bool(reading.value) if reading is not None else None

        motor = by_type.get(SENSOR_MOTOR_SPEED)
        if motor is not None:
            # The pump motor only runs while cooking; this is the most
            # reliable cooking indicator after a Home Assistant restart.
            self._cooking_hint = motor.value > 0

        return AnovaNanoData(
            unit_raw=unit_raw,
            is_celsius=unit_is_celsius(unit_raw),
            setpoint=setpoint_raw / unit_scale(unit_raw),
            water_temp=temp(SENSOR_WATER_TEMP),
            heater_temp=temp(SENSOR_HEATER_TEMP),
            triac_temp=temp(SENSOR_TRIAC_TEMP),
            motor_speed=motor.value if motor is not None else None,
            water_low_sensor=boolean(SENSOR_WATER_LOW),
            water_leak_sensor=boolean(SENSOR_WATER_LEAK),
            timer_minutes=timer,
            is_cooking=self._cooking_hint,
            alerts=self.data.alerts if self.data is not None else 0,
            firmware=self._firmware,
        )

    @callback
    def _handle_async_state(self, state: AsyncState) -> None:
        """Merge an asynchronous device notification into the current data."""
        if self.data is None:
            return
        updates: dict[str, Any] = {}
        if state.water_temp is not None:
            temperature = state.water_temp.temperature
            if temperature is not None:
                updates["water_temp"] = temperature
        if state.alerts is not None:
            updates["alerts"] = state.alerts
            if state.alerts & ALERT_COOKING_STARTED:
                self._cooking_hint = True
                updates["is_cooking"] = True
        if updates:
            self.async_set_updated_data(replace(self.data, **updates))

    @callback
    def _handle_disconnect(self) -> None:
        """Mark entities unavailable and schedule a reconnect attempt."""
        self.last_update_success = False
        self.async_update_listeners()
        self.async_request_refresh()

    def set_cooking_hint(self, cooking: bool) -> None:
        """Record a locally issued start/stop command."""
        self._cooking_hint = cooking

    async def async_execute(
        self, func: Callable[..., Awaitable[_T]], *args: Any
    ) -> _T:
        """Run a device command, connecting first if needed."""
        try:
            if not self.client.is_connected:
                await self.client.connect()
            return await func(*args)
        except (AnovaNanoError, BleakError, asyncio.TimeoutError) as err:
            raise HomeAssistantError(
                f"Failed to communicate with {self.entry.title}: {err}"
            ) from err
        finally:
            self.async_request_refresh()
