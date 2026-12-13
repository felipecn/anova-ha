"""Unit tests for the Anova Nano protocol layer (no Home Assistant needed).

Run with: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
import random
import sys
import types
import unittest

# Load const.py and protocol.py as a synthetic package so their relative
# imports work without importing the HA-dependent integration __init__.py.
COMP_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "anova_nano"
PKG = "_anova_nano_test"

_pkg = types.ModuleType(PKG)
_pkg.__path__ = [str(COMP_DIR)]
sys.modules[PKG] = _pkg
for _name in ("const", "protocol"):
    _spec = importlib.util.spec_from_file_location(
        f"{PKG}.{_name}", COMP_DIR / f"{_name}.py"
    )
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules[f"{PKG}.{_name}"] = _mod
    _spec.loader.exec_module(_mod)

const = sys.modules[f"{PKG}.const"]
protocol = sys.modules[f"{PKG}.protocol"]


class TestCobs(unittest.TestCase):
    """COBS encoding/decoding."""

    def test_known_vector(self):
        # SET_TEMP_SETPOINT with IntegerValue(655) -> 65.5 degrees.
        frame = protocol.build_command(
            const.MSG_SET_TEMP_SETPOINT, protocol.encode_integer_value(655)
        )
        self.assertEqual(frame, bytes.fromhex("01 05 03 08 8f 05 00"))

    def test_roundtrip(self):
        cases = [
            b"",
            b"\x00",
            b"\x00\x00",
            b"\x01\x02\x03",
            b"\x00\x07\x08\x00",
            bytes(range(256)),
            b"\x11" * 253,
            b"\x11" * 254,
            b"\x11" * 255,
            b"\x11" * 512,
        ]
        rng = random.Random(42)
        cases += [bytes(rng.randrange(256) for _ in range(rng.randrange(600))) for _ in range(50)]
        for data in cases:
            with self.subTest(data=data[:16]):
                encoded = protocol.cobs_encode(data)
                self.assertEqual(encoded[-1], 0)
                self.assertNotIn(0, encoded[:-1])
                self.assertEqual(protocol.cobs_decode(encoded[:-1]), data)

    def test_decode_rejects_zero(self):
        with self.assertRaises(protocol.ProtocolError):
            protocol.cobs_decode(b"\x01\x00")

    def test_decode_rejects_truncated(self):
        with self.assertRaises(protocol.ProtocolError):
            protocol.cobs_decode(b"\x05\x01\x02")


class TestIntegerValue(unittest.TestCase):
    """IntegerValue protobuf messages."""

    def test_roundtrip(self):
        for value in (0, 1, 127, 128, 300, 655, 6000, 2**31 - 1, -1, -5):
            with self.subTest(value=value):
                payload = protocol.encode_integer_value(value)
                self.assertEqual(protocol.parse_integer_value(payload), value)

    def test_unit_response_frame(self):
        # Frame observed for GET_TEMP_UNITS returning Celsius (0):
        # header 00 07 + IntegerValue(0), COBS encoded.
        frame = bytes.fromhex("01 03 07 08 01 00")
        domain, msg_type, payload = protocol.split_frame(frame)
        self.assertEqual(domain, const.DOMAIN_CONFIG)
        self.assertEqual(msg_type, const.MSG_GET_TEMP_UNITS)
        self.assertEqual(protocol.parse_integer_value(payload), 0)

    def test_frame_without_terminator(self):
        frame = protocol.cobs_encode(b"\x00\x04\x08\x8f\x05")
        domain, msg_type, payload = protocol.split_frame(frame[:-1])
        self.assertEqual(msg_type, const.MSG_GET_TEMP_SETPOINT)
        self.assertEqual(protocol.parse_integer_value(payload), 655)


class TestSensors(unittest.TestCase):
    """SensorValue / SensorValueList messages."""

    def test_sensor_value_list(self):
        # WaterTemp = 55.2 C (552, units 0, type 0)
        water = bytes.fromhex("08 a8 04 10 00 18 00")
        # MotorSpeed = 300 (units 2, type 7)
        motor = bytes.fromhex("08 ac 02 10 02 18 07")
        payload = (
            b"\x0a" + bytes([len(water)]) + water
            + b"\x0a" + bytes([len(motor)]) + motor
        )
        readings = protocol.parse_sensor_value_list(payload)
        self.assertEqual(len(readings), 2)
        self.assertEqual(readings[0].sensor_type, const.SENSOR_WATER_TEMP)
        self.assertAlmostEqual(readings[0].temperature, 55.2)
        self.assertEqual(readings[1].sensor_type, const.SENSOR_MOTOR_SPEED)
        self.assertEqual(readings[1].value, 300)
        self.assertIsNone(readings[1].temperature)

    def test_temperature_scales(self):
        for units, value, expected in (
            (const.UNIT_DEGREES_POINT_1C, 655, 65.5),
            (const.UNIT_DEGREES_POINT_1F, 1346, 134.6),
            (const.UNIT_DEGREES_POINT_01C, 6550, 65.5),
            (const.UNIT_DEGREES_C, 65, 65.0),
        ):
            reading = protocol.SensorReading(value=value, units=units, sensor_type=0)
            self.assertAlmostEqual(reading.temperature, expected)

    def test_unit_helpers(self):
        self.assertEqual(protocol.unit_scale(const.UNIT_DEGREES_POINT_1C), 10)
        self.assertEqual(protocol.unit_scale(const.UNIT_DEGREES_POINT_01F), 100)
        self.assertTrue(protocol.unit_is_celsius(const.UNIT_DEGREES_POINT_1C))
        self.assertTrue(protocol.unit_is_celsius(const.UNIT_DEGREES_C))
        self.assertFalse(protocol.unit_is_celsius(const.UNIT_DEGREES_POINT_1F))
        self.assertFalse(protocol.unit_is_celsius(const.UNIT_DEGREES_F))


class TestFirmwareInfo(unittest.TestCase):
    """FirmwareInfo messages."""

    def test_parse(self):
        payload = (
            b"\x0a\x03abc"
            b"\x12\x051.2.3"
            b"\x18" + protocol.encode_varint(1700000000)
        )
        info = protocol.parse_firmware_info(payload)
        self.assertEqual(info.commit_id, "abc")
        self.assertEqual(info.tag_id, "1.2.3")
        self.assertEqual(info.date_code, 1700000000)

    def test_non_utf8_commit(self):
        payload = b"\x0a\x02\xff\xfe"
        info = protocol.parse_firmware_info(payload)
        self.assertEqual(info.commit_id, "fffe")


class TestAsyncState(unittest.TestCase):
    """Asynchronous DeviceState notifications."""

    def _device_state_payload(self) -> bytes:
        water = bytes.fromhex("08 a8 04 10 00 18 00")  # 55.2 C
        alerts = bytes.fromhex("08 00 10 22")  # prev=0, curr=0x22
        return (
            b"\x0a" + bytes([len(water)]) + water
            + b"\x12" + bytes([len(alerts)]) + alerts
        )

    def test_parse_device_state(self):
        state = protocol.parse_device_state(self._device_state_payload())
        self.assertAlmostEqual(state.water_temp.temperature, 55.2)
        self.assertEqual(state.prev_alerts, 0)
        self.assertEqual(
            state.alerts, const.ALERT_WATER_LOW | const.ALERT_COOKING_STARTED
        )

    def test_decode_async_frame_with_header(self):
        raw = bytes([const.DOMAIN_CONFIG, const.MSG_SYSTEM_ALERT_VECTOR])
        raw += self._device_state_payload()
        frame = protocol.cobs_encode(raw)
        state = protocol.decode_async_frame(frame)
        self.assertAlmostEqual(state.water_temp.temperature, 55.2)
        self.assertEqual(state.alerts, 0x22)

    def test_decode_bare_alert_vector(self):
        raw = bytes.fromhex("08 00 10 02")  # COOKING_STARTED
        state = protocol.decode_async_frame(protocol.cobs_encode(raw))
        self.assertIsNone(state.water_temp)
        self.assertEqual(state.alerts, const.ALERT_COOKING_STARTED)

    def test_empty_payload_rejected(self):
        with self.assertRaises(protocol.ProtocolError):
            protocol.parse_device_state(b"")


if __name__ == "__main__":
    unittest.main()
