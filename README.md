# Anova Nano for Home Assistant (Bluetooth LE)

A Home Assistant custom integration that connects to **Anova Precision Cooker
Nano** sous vide devices locally over **Bluetooth Low Energy** — no cloud, no
Wi-Fi, no Anova account required.

It implements the official Anova Nano BLE protocol (COBS-framed protobuf
messages) as documented at
[developer.anovaculinary.com](https://developer.anovaculinary.com/docs/devices/nano/ble-protocol),
with no third-party Python dependencies.

## Features

- **Automatic Bluetooth discovery** — powered-on Nanos are discovered by Home
  Assistant's Bluetooth stack; manual setup by address is also supported.
- **Water heater entity** — current water temperature, target temperature
  (0.5° steps), and start/stop cooking via operation modes `off` / `cooking`.
- **Sensors** — water temperature, target temperature, cook timer remaining,
  motor speed, heater/triac temperatures (diagnostic), firmware version.
- **Problem binary sensors** — running, water low, water leak, motor stuck,
  heater/triac over temperature.
- **Cook timer number** — set the cooking timer in minutes (0 disables it).
- **Push updates** — the device's asynchronous notifications update the water
  temperature and alert flags between 30-second polls.
- **Auto-reconnect** — the connection is re-established automatically after
  the cooker goes out of range or is power-cycled.

## Installation

### HACS (recommended)

1. Add this repository to HACS as a custom repository
   (category: *Integration*), or copy the files manually (below).
2. Install **Anova Nano (BLE)**.
3. Restart Home Assistant.

### Manual

Copy `custom_components/anova_nano` into the `custom_components` directory of
your Home Assistant configuration and restart Home Assistant.

## Setup

1. Power on the cooker and **disconnect it from the Anova app** — the Nano
   only accepts one BLE connection at a time.
2. The device should be discovered automatically (Settings → Devices &
   Services). Otherwise add the **Anova Nano** integration manually and enter
   its Bluetooth address.
3. Entities appear under a single device named after your cooker.

A Bluetooth adapter or proxy reachable by Home Assistant is required (the
integration depends on the built-in `bluetooth` integration).

## Notes & limitations

- Temperatures are reported in the unit configured on the device (°C or °F);
  Home Assistant converts them for display automatically.
- The cooking state is inferred from the pump motor speed reported by the
  device, combined with start/stop commands and device alert notifications.
- The cook timer only counts down while cooking; the value shown is the
  timer value reported by the device, in minutes.
- This integration targets the **Nano** (BLE-only). The original Anova
  Precision Cooker Bluetooth uses a different (ASCII) protocol, and Wi-Fi
  models are supported by the built-in `anova` integration.

## Development

The protocol layer (`protocol.py`) is pure Python with no Home Assistant
dependencies. Run its unit tests with:

```sh
python3 -m unittest discover -s tests -v
```

Protocol references:

- [Anova Nano BLE protocol docs](https://developer.anovaculinary.com/docs/devices/nano/ble-protocol)
- [anova-culinary/developer-project-nano](https://github.com/anova-culinary/developer-project-nano)
  (official reference implementation and `nano.proto`)
