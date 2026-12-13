"""BLE client for the Anova Nano."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any

from bleak import BleakClient
from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import establish_connection

from .const import (
    ASYNC_CHAR_UUID,
    CHUNK_SIZE,
    COMMAND_TIMEOUT_SECONDS,
    MSG_GET_COOKING_TIMER,
    MSG_GET_FIRMWARE_INFO,
    MSG_GET_SENSORS,
    MSG_GET_TEMP_SETPOINT,
    MSG_GET_TEMP_UNITS,
    MSG_SET_COOKING_TIMER,
    MSG_SET_TEMP_SETPOINT,
    MSG_SET_TEMP_UNITS,
    MSG_START_COOKING,
    MSG_STOP_COOKING,
    RX_CHAR_UUID,
    TX_CHAR_UUID,
    UNIT_DEGREES_POINT_1C,
    UNIT_DEGREES_POINT_1F,
)
from .protocol import (
    AsyncState,
    FirmwareInfo,
    ProtocolError,
    SensorReading,
    build_command,
    decode_async_frame,
    encode_integer_value,
    parse_firmware_info,
    parse_integer_value,
    parse_sensor_value_list,
    split_frame,
)

_LOGGER = logging.getLogger(__name__)


class AnovaNanoError(Exception):
    """Base exception for Anova Nano communication errors."""


class NotConnectedError(AnovaNanoError):
    """Raised when a command is sent while the device is not connected."""


class AnovaNanoClient:
    """Maintains a BLE connection to an Anova Nano and exchanges commands."""

    def __init__(self, ble_device: BLEDevice, name: str) -> None:
        """Initialize the client."""
        self._ble_device = ble_device
        self._name = name
        self._client: BleakClient | None = None
        self._command_lock = asyncio.Lock()
        self._response_queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._async_buffer = bytearray()
        self._async_callback: Callable[[AsyncState], None] | None = None
        self._disconnect_callback: Callable[[], None] | None = None

    @property
    def address(self) -> str:
        """Return the Bluetooth address of the device."""
        return self._ble_device.address

    @property
    def name(self) -> str:
        """Return the device name."""
        return self._name

    @property
    def is_connected(self) -> bool:
        """Return True when the BLE connection is up."""
        return self._client is not None and self._client.is_connected

    def set_ble_device(self, ble_device: BLEDevice) -> None:
        """Update the BLEDevice (e.g. after address resolution by the OS)."""
        self._ble_device = ble_device

    def set_async_callback(self, callback: Callable[[AsyncState], None]) -> None:
        """Register a callback for asynchronous device state notifications."""
        self._async_callback = callback

    def set_disconnect_callback(self, callback: Callable[[], None]) -> None:
        """Register a callback invoked when the device disconnects."""
        self._disconnect_callback = callback

    async def connect(self) -> None:
        """Connect to the device and subscribe to notifications."""
        if self.is_connected:
            return
        _LOGGER.debug("Connecting to %s (%s)", self._name, self.address)
        client = await establish_connection(
            BleakClient,
            self._ble_device,
            self._name,
            disconnected_callback=self._on_disconnect,
        )
        try:
            await client.start_notify(RX_CHAR_UUID, self._on_rx_notification)
            await client.start_notify(ASYNC_CHAR_UUID, self._on_async_notification)
        except (BleakError, asyncio.TimeoutError):
            await client.disconnect()
            raise
        self._client = client
        _LOGGER.debug("Connected to %s (%s)", self._name, self.address)

    async def disconnect(self) -> None:
        """Disconnect from the device."""
        client = self._client
        self._client = None
        if client is not None and client.is_connected:
            await client.disconnect()

    def _on_disconnect(self, client: BleakClient) -> None:
        """Handle an unexpected disconnection."""
        _LOGGER.debug("%s (%s) disconnected", self._name, self.address)
        self._client = None
        self._async_buffer.clear()
        # Unblock any command waiting for a response.
        self._response_queue.put_nowait(None)
        if self._disconnect_callback is not None:
            self._disconnect_callback()

    def _on_rx_notification(self, characteristic: Any, data: bytearray) -> None:
        """Queue command response chunks."""
        self._response_queue.put_nowait(bytes(data))

    def _on_async_notification(self, characteristic: Any, data: bytearray) -> None:
        """Reassemble and dispatch asynchronous state notifications."""
        chunk = bytes(data)
        self._async_buffer.extend(chunk)
        if len(chunk) >= CHUNK_SIZE and chunk[-1:] != b"\x00":
            return
        frame = bytes(self._async_buffer)
        self._async_buffer.clear()
        try:
            state = decode_async_frame(frame)
        except ProtocolError:
            _LOGGER.debug("Ignoring unparsable async frame: %s", frame.hex())
            return
        if self._async_callback is not None:
            self._async_callback(state)

    async def send_command(self, msg_type: int, payload: bytes = b"") -> bytes:
        """Send a command and return the decoded response payload.

        Commands are serialized with a lock; the response is aggregated from
        RX notifications until a chunk is shorter than 20 bytes or ends with
        the zero frame delimiter.
        """
        async with self._command_lock:
            if not self.is_connected or self._client is None:
                raise NotConnectedError("Device is not connected")
            # Drop any stale response data.
            while not self._response_queue.empty():
                self._response_queue.get_nowait()

            frame = build_command(msg_type, payload)
            for i in range(0, len(frame), CHUNK_SIZE):
                await self._client.write_gatt_char(
                    TX_CHAR_UUID, frame[i : i + CHUNK_SIZE], response=True
                )

            chunks: list[bytes] = []
            while True:
                chunk = await asyncio.wait_for(
                    self._response_queue.get(), timeout=COMMAND_TIMEOUT_SECONDS
                )
                if chunk is None:
                    raise NotConnectedError("Device disconnected during command")
                chunks.append(chunk)
                if len(chunk) < CHUNK_SIZE or chunk[-1] == 0:
                    break

            domain, response_type, response_payload = split_frame(b"".join(chunks))
            if response_type != msg_type:
                _LOGGER.debug(
                    "Unexpected response type %s for command %s", response_type, msg_type
                )
            return response_payload

    # -- Typed commands -----------------------------------------------------

    async def get_temp_unit(self) -> int:
        """Read the device temperature unit (raw UnitType value)."""
        return parse_integer_value(await self.send_command(MSG_GET_TEMP_UNITS))

    async def get_setpoint(self) -> int:
        """Read the target temperature as a raw scaled integer."""
        return parse_integer_value(await self.send_command(MSG_GET_TEMP_SETPOINT))

    async def get_sensors(self) -> list[SensorReading]:
        """Read all sensor values."""
        return parse_sensor_value_list(await self.send_command(MSG_GET_SENSORS))

    async def get_timer(self) -> int:
        """Read the cooking timer (minutes)."""
        return parse_integer_value(await self.send_command(MSG_GET_COOKING_TIMER))

    async def get_firmware_info(self) -> FirmwareInfo:
        """Read firmware information."""
        return parse_firmware_info(await self.send_command(MSG_GET_FIRMWARE_INFO))

    async def set_setpoint(self, raw_value: int) -> None:
        """Set the target temperature (raw scaled integer)."""
        await self.send_command(MSG_SET_TEMP_SETPOINT, encode_integer_value(raw_value))

    async def set_temp_unit(self, celsius: bool) -> None:
        """Set the device temperature unit."""
        unit = UNIT_DEGREES_POINT_1C if celsius else UNIT_DEGREES_POINT_1F
        await self.send_command(MSG_SET_TEMP_UNITS, encode_integer_value(unit))

    async def set_timer(self, minutes: int) -> None:
        """Set the cooking timer in minutes (0 disables it)."""
        await self.send_command(MSG_SET_COOKING_TIMER, encode_integer_value(minutes))

    async def start_cooking(self) -> None:
        """Start cooking."""
        await self.send_command(MSG_START_COOKING)

    async def stop_cooking(self) -> None:
        """Stop cooking."""
        await self.send_command(MSG_STOP_COOKING)
