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

## Signal K paths

The SDM230 measurements are published beneath the `electrical.ev` path:

| Signal K path | Description | Unit |
|---|---|---|
| `electrical.ev.voltage` | Line-to-neutral voltage | V |
| `electrical.ev.current` | Current | A |
| `electrical.ev.activePower` | Active power | W |
| `electrical.ev.apparentPower` | Apparent power | VA |
| `electrical.ev.reactivePower` | Reactive power | VAr |
| `electrical.ev.powerFactor` | Power factor | — |
| `electrical.ev.phaseAngle` | Phase angle | degrees |
| `electrical.ev.frequency` | AC frequency | Hz |
| `electrical.ev.importActiveEnergy` | Imported active energy | kWh |
| `electrical.ev.exportActiveEnergy` | Exported active energy | kWh |
| `electrical.ev.totalActiveEnergy` | Total active energy | kWh |

Signal K metadata describing each path and its units is published when the
publisher connects to the server.


## Modbus RTU resilience

Each register transaction is retried once after a communication failure.
A 10 ms minimum gap is enforced between RTU requests. If both attempts fail,
the measurement is omitted from that SignalK update and the existing warning
is logged.



## systemd deployment

The deployment is portable: neither the login name nor repository path is
hard-coded in the service stored in this project.

Run the installer from the cloned repository:

```bash
sudo ./systemd/install-service.sh
```

The installer determines the invoking user from `SUDO_USER`, determines that
user's primary group, discovers the repository's actual absolute path, and
generates `/etc/systemd/system/sdm230-signalk.service` from
`systemd/sdm230-signalk.service.in`.

For example, a repository under `/home/fred/software/sdm230-signalk` will
produce a service that runs as `fred` from that directory.

The installer deliberately does not start the service. Review:

```bash
cat /etc/default/sdm230-signalk
cat /etc/systemd/system/sdm230-signalk.service
```

Then enable and start it:

```bash
sudo systemctl enable --now sdm230-signalk
systemctl status sdm230-signalk --no-pager
journalctl -u sdm230-signalk -f
```

SignalK credentials are stored under `~/.config/sdm230-signalk/` for the
account running the service. Existing credentials for that user are reused;
otherwise the normal SignalK Access Request procedure runs.

The unit starts after `network-online.target` and SignalK, restarts after
failures, and logs through journald.
