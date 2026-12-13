"""Constants for the Anova Nano integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "anova_nano"

DEFAULT_NAME: Final = "Anova Nano"
MANUFACTURER: Final = "Anova Culinary"
MODEL: Final = "Precision Cooker Nano"

# GATT service/characteristic UUIDs (official Anova Nano protocol).
SERVICE_UUID: Final = "0e140000-0af1-4582-a242-773e63054c68"
TX_CHAR_UUID: Final = "0e140001-0af1-4582-a242-773e63054c68"
RX_CHAR_UUID: Final = "0e140002-0af1-4582-a242-773e63054c68"
ASYNC_CHAR_UUID: Final = "0e140003-0af1-4582-a242-773e63054c68"

# Maximum BLE write chunk size used by the device.
CHUNK_SIZE: Final = 20

# Protocol domains (nano.proto DomainType).
DOMAIN_CONFIG: Final = 0

# Config domain message types (nano.proto ConfigDomainMessageType).
MSG_SET_TEMP_SETPOINT: Final = 3
MSG_GET_TEMP_SETPOINT: Final = 4
MSG_GET_SENSORS: Final = 5
MSG_SET_TEMP_UNITS: Final = 6
MSG_GET_TEMP_UNITS: Final = 7
MSG_GET_COOKING_POWER_LEVEL: Final = 9
MSG_START_COOKING: Final = 10
MSG_STOP_COOKING: Final = 11
MSG_SET_COOKING_TIMER: Final = 16
MSG_STOP_COOKING_TIMER: Final = 17
MSG_GET_COOKING_TIMER: Final = 18
MSG_CANCEL_COOKING_TIMER: Final = 19
MSG_GET_DEVICE_INFO: Final = 25
MSG_GET_FIRMWARE_INFO: Final = 26
MSG_SYSTEM_ALERT_VECTOR: Final = 27

# UnitType enum (nano.proto).
UNIT_DEGREES_POINT_1C: Final = 0
UNIT_DEGREES_POINT_1F: Final = 1
UNIT_MOTOR_SPEED: Final = 2
UNIT_BOOLEAN: Final = 3
UNIT_DEGREES_POINT_01C: Final = 4
UNIT_DEGREES_POINT_01F: Final = 5
UNIT_DEGREES_C: Final = 6
UNIT_DEGREES_F: Final = 7

# SensorValue.SensorType enum (nano.proto).
SENSOR_WATER_TEMP: Final = 0
SENSOR_HEATER_TEMP: Final = 1
SENSOR_TRIAC_TEMP: Final = 2
SENSOR_UNUSED_TEMP: Final = 3
SENSOR_INTERNAL_TEMP: Final = 4
SENSOR_WATER_LOW: Final = 5
SENSOR_WATER_LEAK: Final = 6
SENSOR_MOTOR_SPEED: Final = 7

# SysAlertBitVector.Flag bits (nano.proto).
ALERT_HEATING_RATE_UPDATED: Final = 1
ALERT_COOKING_STARTED: Final = 2
ALERT_SET_POINT_REACHED: Final = 4
ALERT_EVENT_LOG_FULL: Final = 8
ALERT_WATER_LEAK: Final = 16
ALERT_WATER_LOW: Final = 32
ALERT_MOTOR_STUCK: Final = 64
ALERT_HEATER_OVER_TEMP: Final = 128
ALERT_TRIAC_OVER_TEMP: Final = 256
ALERT_COOKING_TIMER_STARTED: Final = 512
ALERT_SETPOINT_CHANGED: Final = 1024
ALERT_UNITS_CHANGED: Final = 2048
ALERT_RESET: Final = 4096
ALERT_COOKING_TIMER_EXPIRED: Final = 8192
ALERT_DELTA_TEMP: Final = 16384

# Temperature limits reported by Anova's reference implementation.
MIN_TEMP_C: Final = 0.0
MAX_TEMP_C: Final = 92.0
MIN_TEMP_F: Final = 32.0
MAX_TEMP_F: Final = 197.0

# Cooking timer limits (minutes).
MAX_TIMER_MINUTES: Final = 6000

UPDATE_INTERVAL_SECONDS: Final = 30
COMMAND_TIMEOUT_SECONDS: Final = 10.0
