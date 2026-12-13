"""Anova Nano BLE protocol helpers.

Implements the COBS framing and a minimal subset of the protobuf messages
from Anova's official ``nano.proto`` without requiring the protobuf runtime.

Frame format: ``[domain][message_type][protobuf payload]`` -> COBS encode ->
append ``0x00`` terminator -> split into <= 20 byte BLE chunks.

Reference: https://developer.anovaculinary.com/docs/devices/nano/ble-protocol
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from .const import (
    DOMAIN_CONFIG,
    MSG_SYSTEM_ALERT_VECTOR,
    UNIT_DEGREES_C,
    UNIT_DEGREES_F,
    UNIT_DEGREES_POINT_01C,
    UNIT_DEGREES_POINT_01F,
    UNIT_DEGREES_POINT_1C,
    UNIT_DEGREES_POINT_1F,
)


class ProtocolError(ValueError):
    """Raised when a device message cannot be parsed."""


# ---------------------------------------------------------------------------
# COBS (Consistent Overhead Byte Stuffing)
# ---------------------------------------------------------------------------


def cobs_encode(data: bytes) -> bytes:
    """COBS-encode data and append the trailing zero frame delimiter."""
    output = bytearray([0])
    code_ptr = 0
    code = 1
    for byte in data:
        if byte == 0:
            output[code_ptr] = code
            code_ptr = len(output)
            output.append(0)
            code = 1
        else:
            output.append(byte)
            code += 1
            if code == 0xFF:
                output[code_ptr] = code
                code_ptr = len(output)
                output.append(0)
                code = 1
    output[code_ptr] = code
    output.append(0)
    return bytes(output)


def cobs_decode(data: bytes) -> bytes:
    """Decode a COBS frame (without the trailing zero delimiter)."""
    output = bytearray()
    i = 0
    while i < len(data):
        code = data[i]
        i += 1
        if code == 0:
            raise ProtocolError("Zero byte inside COBS frame")
        block_len = code - 1
        if i + block_len > len(data):
            raise ProtocolError("Truncated COBS frame")
        output.extend(data[i : i + block_len])
        i += block_len
        if code < 0xFF and i < len(data):
            output.append(0)
    return bytes(output)


# ---------------------------------------------------------------------------
# Minimal protobuf wire-format helpers
# ---------------------------------------------------------------------------


def encode_varint(value: int) -> bytes:
    """Encode an integer as a protobuf varint (int32/int64 two's complement)."""
    if value < 0:
        value += 1 << 64
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _read_varint(data: bytes, pos: int) -> tuple[int, int]:
    result = 0
    shift = 0
    while True:
        if pos >= len(data):
            raise ProtocolError("Truncated varint")
        byte = data[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, pos
        shift += 7
        if shift > 63:
            raise ProtocolError("Varint too long")


def _signed(value: int) -> int:
    """Interpret a varint as a signed two's complement integer."""
    return value - (1 << 64) if value >= 1 << 63 else value


def iter_fields(data: bytes) -> Iterator[tuple[int, int, int | bytes]]:
    """Yield (field_number, wire_type, value) tuples from protobuf bytes."""
    pos = 0
    while pos < len(data):
        tag, pos = _read_varint(data, pos)
        field_number, wire_type = tag >> 3, tag & 0x07
        if field_number == 0:
            raise ProtocolError("Invalid protobuf field number 0")
        if wire_type == 0:
            value, pos = _read_varint(data, pos)
            yield field_number, wire_type, value
        elif wire_type == 2:
            length, pos = _read_varint(data, pos)
            if pos + length > len(data):
                raise ProtocolError("Truncated length-delimited field")
            yield field_number, wire_type, data[pos : pos + length]
            pos += length
        elif wire_type == 5:
            yield field_number, wire_type, data[pos : pos + 4]
            pos += 4
        elif wire_type == 1:
            yield field_number, wire_type, data[pos : pos + 8]
            pos += 8
        else:
            raise ProtocolError(f"Unsupported protobuf wire type {wire_type}")


# ---------------------------------------------------------------------------
# Command building / response framing
# ---------------------------------------------------------------------------


def encode_integer_value(value: int) -> bytes:
    """Serialize an ``IntegerValue`` protobuf message."""
    return b"\x08" + encode_varint(value)


def build_command(msg_type: int, payload: bytes = b"") -> bytes:
    """Build a complete COBS-framed command for the CONFIG domain."""
    return cobs_encode(bytes([DOMAIN_CONFIG, msg_type]) + payload)


def split_frame(frame: bytes) -> tuple[int, int, bytes]:
    """Decode a response frame into (domain, message_type, payload)."""
    if frame.endswith(b"\x00"):
        frame = frame[:-1]
    decoded = cobs_decode(frame)
    if len(decoded) < 2:
        raise ProtocolError("Response frame too short")
    return decoded[0], decoded[1], decoded[2:]


def parse_integer_value(payload: bytes) -> int:
    """Parse an ``IntegerValue`` message payload."""
    for field, wire_type, value in iter_fields(payload):
        if field == 1 and wire_type == 0:
            return _signed(value)
    raise ProtocolError("IntegerValue missing value field")


# ---------------------------------------------------------------------------
# Sensors
# ---------------------------------------------------------------------------

# UnitType -> (scale factor, unit string)
UNIT_SCALES: dict[int, tuple[int, str]] = {
    UNIT_DEGREES_POINT_1C: (10, "C"),
    UNIT_DEGREES_POINT_1F: (10, "F"),
    UNIT_DEGREES_POINT_01C: (100, "C"),
    UNIT_DEGREES_POINT_01F: (100, "F"),
    UNIT_DEGREES_C: (1, "C"),
    UNIT_DEGREES_F: (1, "F"),
}


def unit_scale(raw_unit: int) -> int:
    """Scale factor between device integer values and degrees."""
    return UNIT_SCALES.get(raw_unit, (10, "C"))[0]


def unit_is_celsius(raw_unit: int) -> bool:
    """Return True when the raw UnitType value represents Celsius."""
    return UNIT_SCALES.get(raw_unit, (10, "C"))[1] == "C"


@dataclass(frozen=True)
class SensorReading:
    """A single ``SensorValue`` protobuf message."""

    value: int
    units: int
    sensor_type: int

    @property
    def temperature(self) -> float | None:
        """Value converted to degrees, or None for non-temperature units."""
        if self.units in UNIT_SCALES:
            return self.value / UNIT_SCALES[self.units][0]
        return None


def parse_sensor_value(payload: bytes) -> SensorReading:
    """Parse a ``SensorValue`` message payload."""
    value = units = sensor_type = 0
    for field, wire_type, raw in iter_fields(payload):
        if wire_type != 0:
            continue
        if field == 1:
            value = _signed(raw)
        elif field == 2:
            units = raw
        elif field == 3:
            sensor_type = raw
    return SensorReading(value=value, units=units, sensor_type=sensor_type)


def parse_sensor_value_list(payload: bytes) -> list[SensorReading]:
    """Parse a ``SensorValueList`` message payload."""
    readings = []
    for field, wire_type, raw in iter_fields(payload):
        if field == 1 and wire_type == 2:
            readings.append(parse_sensor_value(raw))
    return readings


# ---------------------------------------------------------------------------
# Firmware info
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FirmwareInfo:
    """A ``FirmwareInfo`` protobuf message."""

    commit_id: str
    tag_id: str
    date_code: int


def _decode_string(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.hex()


def parse_firmware_info(payload: bytes) -> FirmwareInfo:
    """Parse a ``FirmwareInfo`` message payload."""
    commit_id = tag_id = ""
    date_code = 0
    for field, wire_type, raw in iter_fields(payload):
        if field == 1 and wire_type == 2:
            commit_id = _decode_string(raw)
        elif field == 2 and wire_type == 2:
            tag_id = _decode_string(raw)
        elif field == 3 and wire_type == 0:
            date_code = raw
    return FirmwareInfo(commit_id=commit_id, tag_id=tag_id, date_code=date_code)


# ---------------------------------------------------------------------------
# Asynchronous device state notifications
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AsyncState:
    """Parsed asynchronous notification (``DeviceState``/alert vector)."""

    water_temp: SensorReading | None = None
    prev_alerts: int | None = None
    alerts: int | None = None


def parse_device_state(payload: bytes) -> AsyncState:
    """Parse a ``DeviceState`` (or bare ``SysAlertBitVector``) payload."""
    water_temp: SensorReading | None = None
    prev_alerts: int | None = None
    alerts: int | None = None
    for field, wire_type, raw in iter_fields(payload):
        if field == 1 and wire_type == 2:
            water_temp = parse_sensor_value(raw)
        elif field == 2 and wire_type == 2:
            for alert_field, alert_wire, alert_value in iter_fields(raw):
                if alert_wire != 0:
                    continue
                if alert_field == 1:
                    prev_alerts = alert_value
                elif alert_field == 2:
                    alerts = alert_value
        elif field == 1 and wire_type == 0:
            # Bare SysAlertBitVector message.
            prev_alerts = raw
        elif field == 2 and wire_type == 0:
            alerts = raw
    if water_temp is None and prev_alerts is None and alerts is None:
        raise ProtocolError("No recognizable DeviceState fields")
    return AsyncState(water_temp=water_temp, prev_alerts=prev_alerts, alerts=alerts)


def decode_async_frame(frame: bytes) -> AsyncState:
    """Decode a complete async notification frame, tolerating a header."""
    if frame.endswith(b"\x00"):
        frame = frame[:-1]
    decoded = cobs_decode(frame)
    if len(decoded) < 2:
        raise ProtocolError("Async frame too short")
    # Async messages may carry the same [domain][message_type] header as
    # command responses; strip it when present.
    if decoded[0] == DOMAIN_CONFIG and decoded[1] <= MSG_SYSTEM_ALERT_VECTOR:
        decoded = decoded[2:]
    return parse_device_state(decoded)
