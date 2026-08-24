# sdm230-signalk

Read an **Eastron SDM230 energy meter** over **RS485 / Modbus RTU** and
publish its measurements to **Signal K**.

`sdm230-signalk` is a lightweight Python bridge for using an inexpensive
DIN-rail energy meter as a Signal K data source. It is particularly
useful for monitoring **solar installations, EV charging, grid
import/export, generators, shore power, or other AC circuits** using an
RS485 interface attached to a Raspberry Pi or other Linux host.

The project was developed and field-tested as an EV charging meter on an
off-grid solar installation.

## Features

-   SDM230 Modbus RTU communication
-   RS485 serial transport
-   Signal K value and metadata mapping
-   authenticated WebSocket publication
-   automatic Signal K device access provisioning
-   persistent client UUID and token storage
-   Signal K `hello` validation
-   automatic use of the server `self` value as the default context
-   reconnect after WebSocket failure
-   retry of failed Modbus transactions
-   configurable polling interval and serial settings
-   command-line and environment configuration
-   portable systemd deployment

## Tested hardware

The original installation uses:

-   Eastron SDM230-Modbus energy meter
-   Raspberry Pi running Linux
-   Waveshare RS485/CAN HAT, using its RS485 interface
-   9600 baud, 8N1
-   Modbus slave address 1

The software communicates through a normal Linux serial device, so other
Linux-compatible RS485 interfaces should also be usable by selecting the
appropriate device, for example `/dev/ttyUSB0`.

## Requirements

-   Python 3
-   `pyserial`
-   `websocket-client`
-   a Signal K server
-   permission for the runtime user to access the selected serial device

Install the Python dependencies:

``` bash
python3 -m pip install -r requirements.txt
```

## Probe the meter

Before involving Signal K, verify communication with the SDM230:

``` bash
python3 src/probe.py
```

A successful probe displays the measurements read directly from the
meter.

## Inspect generated Signal K data

The probe can also display the Signal K documents without publishing
them:

``` bash
python3 src/probe.py --signalk
python3 src/probe.py --signalk-meta
```

## Signal K paths

The SDM230 measurements are currently published beneath the
`electrical.ev` path:

  Signal K path                   Description               Signal K unit
  ------------------------------- ------------------------- ---------------
  `electrical.ev.voltage`         Line-to-neutral voltage   V
  `electrical.ev.current`         Current                   A
  `electrical.ev.realPower`       Real (active) power       W
  `electrical.ev.apparentPower`   Apparent power            VA
  `electrical.ev.reactivePower`   Reactive power            VAr
  `electrical.ev.powerFactor`     Power factor              dimensionless
  `electrical.ev.phaseAngle`      Phase angle               rad
  `electrical.ev.frequency`       AC frequency              Hz
  `electrical.ev.energy.import`   Imported active energy    J
  `electrical.ev.energy.export`   Exported active energy    J
  `electrical.ev.energy.total`    Total active energy       J

The SDM230 reports energy in kWh and phase angle in degrees. These
values are converted to Signal K SI units (joules and radians) before
publication.

Signal K metadata describing the paths, units, display names and
timeouts is published whenever the publisher establishes a connection.

The `electrical.ev` prefix reflects the original EV-meter application.
Making the path prefix configurable is tracked as an enhancement in
[issue #1](https://github.com/smr547/sdm230-signalk/issues/1).

## First-run Signal K provisioning

Normal commissioning does not require manually copying an authentication
token.

Run:

``` bash
python3 src/publisher.py \
  --sk-host localhost \
  --once \
  --verbose
```

If no stored token exists, the publisher:

1.  creates a persistent client UUID;
2.  submits a Signal K access request;
3.  waits while the request is pending;
4.  asks you to approve **SDM230 EV Energy Meter** in the Signal K Admin
    UI;
5.  stores the approved token locally;
6.  connects to Signal K; and
7.  publishes metadata and measurements.

Credentials are stored by default in:

``` text
~/.config/sdm230-signalk/
    client-id
    token
```

The directory is created with mode `0700` where supported and both files
are written with mode `0600`. These files contain installation
identity/credentials and must not be committed to the repository.

Once provisioning has completed, normal operation is simply:

``` bash
python3 src/publisher.py --sk-host localhost
```

## Manual token override

For diagnostics, an existing Signal K token can still be supplied
explicitly:

``` bash
python3 src/publisher.py \
  --sk-host localhost \
  --sk-token 'REAL_TOKEN' \
  --once \
  --verbose
```

An explicit token overrides stored provisioning credentials.

## Signal K context

Unless `--sk-context` is supplied, the publisher uses the server's
`self` value from the Signal K `hello` message.

## Configuration

Runtime settings may be supplied through command-line arguments or
environment variables. See `.env.example` for the available environment
settings.

Common settings include:

``` text
SDM230_PORT=/dev/serial0
SDM230_BAUD=9600
SDM230_SLAVE=1
SDM230_TIMEOUT=1.0
SDM230_POLL_SECONDS=1.0

SIGNALK_HOST=localhost
SIGNALK_PORT=3000
SIGNALK_SOURCE=sdm230
SIGNALK_RECONNECT_SECONDS=2.0
```

For a systemd installation, these values are normally configured in:

``` text
/etc/default/sdm230-signalk
```

After changing that file, restart the service:

``` bash
sudo systemctl restart sdm230-signalk
```

## Modbus RTU resilience

Each register transaction is retried once after a communication failure.
A 10 ms minimum gap is enforced between RTU requests.

If both attempts fail, that measurement is omitted from the current
Signal K update and a warning is logged. Other successfully read
measurements continue to be published.

## Architecture

The implementation deliberately separates the meter, Signal K
representation, transport and deployment concerns:

-   `src/sdm230.py` --- SDM230 / Modbus RTU device model
-   `src/signalk.py` --- Signal K mapping, unit conversion and document
    generation
-   `src/signalk_ws.py` --- authenticated WebSocket transport and
    `hello` validation
-   `src/signalk_access.py` --- access requests, persistent client
    identity and token storage
-   `src/probe.py` --- diagnostic command-line client
-   `src/publisher.py` --- provisioning, meter polling and Signal K
    publication

Metadata is sent after every successful WebSocket connection or
reconnection. Measurements are then published at the configured polling
interval.

## systemd deployment

A portable systemd deployment is included. Neither the login name nor
the repository path is hard-coded in the service template.

From the cloned repository run:

``` bash
sudo ./systemd/install-service.sh
```

The installer determines:

-   the invoking user from `SUDO_USER`;
-   that user's primary group; and
-   the repository's actual absolute path.

It then generates:

``` text
/etc/systemd/system/sdm230-signalk.service
```

from `systemd/sdm230-signalk.service.in`.

The installer deliberately does not start the service. Review the
generated configuration:

``` bash
cat /etc/default/sdm230-signalk
cat /etc/systemd/system/sdm230-signalk.service
```

Then enable and start it:

``` bash
sudo systemctl enable --now sdm230-signalk
```

Check its status:

``` bash
systemctl status sdm230-signalk --no-pager
```

Follow the journal:

``` bash
journalctl -u sdm230-signalk -f
```

Signal K credentials are stored under `~/.config/sdm230-signalk/` for
the account running the service. Existing credentials for that user are
reused; otherwise the normal Signal K Access Request procedure runs.

The unit starts after `network-online.target` and Signal K, restarts
after failures, and logs through journald.

## Applications

Although the initial installation monitors an EV charging circuit, the
same meter and bridge can be useful for:

-   solar generation monitoring;
-   grid import/export monitoring;
-   EV charging;
-   generator output;
-   shore-power monitoring;
-   household or workshop circuits; and
-   other single-phase AC energy measurements.

A future configurable Signal K path prefix will make these alternative
roles easier to represent cleanly.

## Contributing

Bug reports, compatibility reports and enhancement suggestions are
welcome through the GitHub issue tracker.

In particular, reports from users running different SDM230 variants,
RS485 adapters, Raspberry Pi models, Linux distributions or Signal K
versions would be useful.

## License

This project is released under the MIT License. See `LICENSE`.
