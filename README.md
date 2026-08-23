# sdm230-signalk

Read an Eastron SDM230 energy meter over Modbus RTU and map its measurements
to SignalK paths.

Current status: Modbus RTU communication and SignalK value/metadata generation
are implemented. Network transport to a SignalK server is intentionally deferred
to a later commit.

## Tested meter configuration

- Modbus RTU
- 9600 baud
- 8N1
- Slave address 1
- Function code 04 (Read Input Registers)

The defaults assume `/dev/serial0`, but the probe accepts command-line overrides.

## Install

```bash
python3 -m pip install -r requirements.txt
```

The user running the program must have permission to access the serial device.

## Probe the meter

```bash
python3 src/probe.py
```

Override serial settings if required:

```bash
python3 src/probe.py --port /dev/ttyUSB0 --baud 9600 --slave 1
```

## SignalK value delta

```bash
python3 src/probe.py --signalk
```

The SignalK path prefix is `electrical.ev.`.

Energy values are converted from kWh to joules, and phase angle is converted
from degrees to radians at the SignalK boundary.

## SignalK metadata delta

```bash
python3 src/probe.py --signalk-meta
```

Metadata includes units, descriptions, display names, short names and timeouts.

## Architecture

- `src/sdm230.py` owns the SDM230 / Modbus RTU device model.
- `src/signalk.py` owns SignalK path mapping, SI-unit conversion, value deltas
  and metadata deltas.
- `src/probe.py` is the diagnostic command-line client.

SignalK transport will be added separately so that Modbus RTU access,
SignalK mapping and network transport remain independent.
