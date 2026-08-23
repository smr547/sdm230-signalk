# sdm230-signalk

Read an Eastron SDM230 energy meter over Modbus RTU and publish its
measurements to SignalK.

## Current status

- SDM230 Modbus RTU communication
- SignalK value and metadata mapping
- authenticated WebSocket connection
- SignalK hello validation
- automatic use of server `self` as the default context
- reconnect after WebSocket failure
- command-line and environment configuration

## Install

```bash
python3 -m pip install -r requirements.txt
```

## Probe the meter

```bash
python3 src/probe.py
```

## Inspect generated SignalK data

```bash
python3 src/probe.py --signalk
python3 src/probe.py --signalk-meta
```

SignalK paths use the `electrical.ev.` prefix.

## Publish to SignalK

The WebSocket client sends a SignalK token in the initial HTTP
`Authorization: Bearer ...` header. Do not put a token in source control.

For a one-shot commissioning test:

```bash
python3 src/publisher.py \
  --sk-host localhost \
  --sk-token 'REAL_TOKEN' \
  --once \
  --verbose
```

The publisher validates the SignalK `hello` message and, unless
`--sk-context` is supplied, uses the server's `self` value as context.

A successful verbose connection will report the SignalK server version,
roles and self context before metadata and values are sent.

Then run continuously:

```bash
python3 src/publisher.py \
  --sk-host localhost \
  --sk-token 'REAL_TOKEN'
```

All runtime settings also have environment-variable equivalents; see
`.env.example`. The program reads environment variables directly. It does
not automatically load a `.env` file.

## Architecture

- `src/sdm230.py` owns the SDM230 / Modbus RTU device model.
- `src/signalk.py` owns SignalK mapping and document generation.
- `src/signalk_ws.py` owns WebSocket transport and hello validation.
- `src/probe.py` is the diagnostic command-line client.
- `src/publisher.py` orchestrates meter polling and SignalK publication.

Metadata is sent once after every successful WebSocket connection or
reconnection. Values are then sent at the configured polling interval.
