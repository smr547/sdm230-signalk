# sdm230-signalk

Read an Eastron SDM230 energy meter over Modbus RTU and publish its
measurements to SignalK.

## Current status

- SDM230 Modbus RTU communication
- SignalK value and metadata mapping
- authenticated WebSocket publication
- automatic SignalK device access provisioning
- persistent client UUID and token storage
- SignalK hello validation
- automatic use of server `self` as the default context
- reconnect after WebSocket failure
- command-line and environment configuration

## Install

```bash
python3 -m pip install -r requirements.txt
```

The user running the program must have permission to access the serial device.

## Probe the meter

```bash
python3 src/probe.py
```

## Inspect generated SignalK data

```bash
python3 src/probe.py --signalk
python3 src/probe.py --signalk-meta
```

SignalK paths use the `electrical.ev.` prefix. Energy values are converted
from kWh to joules and phase angle is converted from degrees to radians.

## First-run SignalK provisioning

Normal commissioning does not require manually copying a token.

Run:

```bash
python3 src/publisher.py \
  --sk-host localhost \
  --once \
  --verbose
```

If no stored token exists, the publisher:

1. creates a persistent client UUID;
2. submits a SignalK access request;
3. waits while the request is pending;
4. asks you to approve **SDM230 EV Energy Meter** in the SignalK Admin UI;
5. stores the approved token locally;
6. connects to SignalK and publishes metadata and values.

Credentials are stored by default in:

```text
~/.config/sdm230-signalk/
    client-id
    token
```

The directory is created with mode `0700` where supported and both files are
written with mode `0600`. These files contain installation identity/credentials
and must not be committed to the repository.

Once provisioning has completed, normal operation is simply:

```bash
python3 src/publisher.py --sk-host localhost
```

## Manual token override

For diagnostics, an existing token can still be supplied explicitly:

```bash
python3 src/publisher.py \
  --sk-host localhost \
  --sk-token 'REAL_TOKEN' \
  --once \
  --verbose
```

An explicit token overrides stored provisioning credentials.

## SignalK context

Unless `--sk-context` is supplied, the publisher uses the server's `self`
value from the SignalK hello message.

## Architecture

- `src/sdm230.py` owns the SDM230 / Modbus RTU device model.
- `src/signalk.py` owns SignalK mapping and document generation.
- `src/signalk_ws.py` owns WebSocket transport and hello validation.
- `src/signalk_access.py` owns access requests, persistent client identity and token storage.
- `src/probe.py` is the diagnostic command-line client.
- `src/publisher.py` orchestrates provisioning, meter polling and publication.

Metadata is sent once after every successful WebSocket connection or
reconnection. Values are then sent at the configured polling interval.


## Modbus RTU resilience

Each register transaction is retried once after a communication failure.
A 10 ms minimum gap is enforced between RTU requests. If both attempts fail,
the measurement is omitted from that SignalK update and the existing warning
is logged.
