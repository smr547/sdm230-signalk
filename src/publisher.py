#!/usr/bin/env python3

import argparse
import logging
import os
import time

import websocket

from sdm230 import SDM230
from signalk import build_delta, build_meta
from signalk_access import SignalKAccess
from signalk_ws import SignalKWebSocket


LOG = logging.getLogger("sdm230-signalk")


def env(name, default=None):
    value = os.environ.get(name)
    return default if value is None or value == "" else value


def parse_args():
    parser = argparse.ArgumentParser(
        description="Publish SDM230 Modbus RTU measurements to SignalK."
    )

    parser.add_argument(
        "--port",
        default=env("SDM230_PORT", SDM230.DEFAULT_PORT),
        help="Serial port (env: SDM230_PORT)",
    )
    parser.add_argument(
        "--baud",
        type=int,
        default=int(env("SDM230_BAUD", SDM230.DEFAULT_BAUD)),
        help="Baud rate (env: SDM230_BAUD)",
    )
    parser.add_argument(
        "--slave",
        type=int,
        default=int(env("SDM230_SLAVE", SDM230.DEFAULT_SLAVE)),
        help="Modbus slave address (env: SDM230_SLAVE)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=float(env("SDM230_TIMEOUT", 1.0)),
        help="Serial timeout in seconds (env: SDM230_TIMEOUT)",
    )

    parser.add_argument(
        "--sk-host",
        default=env("SIGNALK_HOST"),
        help="SignalK server hostname/IP (env: SIGNALK_HOST)",
    )
    parser.add_argument(
        "--sk-port",
        type=int,
        default=int(env("SIGNALK_PORT", 3000)),
        help="SignalK server port (env: SIGNALK_PORT)",
    )
    parser.add_argument(
        "--sk-token",
        default=env("SIGNALK_TOKEN"),
        help="SignalK authentication token (env: SIGNALK_TOKEN)",
    )
    parser.add_argument(
        "--sk-context",
        default=env("SIGNALK_CONTEXT"),
        help=(
            "SignalK context (env: SIGNALK_CONTEXT). "
            "Default: server 'self' from hello."
        ),
    )
    parser.add_argument(
        "--source",
        default=env("SIGNALK_SOURCE", "sdm230"),
        help="SignalK $source (env: SIGNALK_SOURCE)",
    )
    parser.add_argument(
        "--access-description",
        default=env(
            "SIGNALK_ACCESS_DESCRIPTION",
            "SDM230 EV Energy Meter",
        ),
        help=(
            "Description shown in SignalK Access Requests "
            "(env: SIGNALK_ACCESS_DESCRIPTION)"
        ),
    )
    parser.add_argument(
        "--config-dir",
        default=env("SDM230_SIGNALK_CONFIG_DIR"),
        help=(
            "Credential directory "
            "(env: SDM230_SIGNALK_CONFIG_DIR; "
            "default: ~/.config/sdm230-signalk)"
        ),
    )
    parser.add_argument(
        "--secure",
        action="store_true",
        default=env("SIGNALK_SECURE", "0").lower() in {"1", "true", "yes"},
        help="Use wss:// instead of ws:// (env: SIGNALK_SECURE)",
    )

    parser.add_argument(
        "--poll",
        type=float,
        default=float(env("SDM230_POLL_SECONDS", 1.0)),
        help="Polling period in seconds (env: SDM230_POLL_SECONDS)",
    )
    parser.add_argument(
        "--reconnect",
        type=float,
        default=float(env("SIGNALK_RECONNECT_SECONDS", 2.0)),
        help="Reconnect delay in seconds (env: SIGNALK_RECONNECT_SECONDS)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Send metadata and one measurement delta, then exit",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable informational logging",
    )

    args = parser.parse_args()

    if not args.sk_host:
        parser.error(
            "SignalK host required: use --sk-host or SIGNALK_HOST"
        )

    if args.sk_token in {"<TOKEN>", "TOKEN"}:
        parser.error(
            "--sk-token is still a placeholder; "
            "omit it for automatic provisioning"
        )

    if args.sk_context in {"<CONTEXT>", "CONTEXT"}:
        parser.error(
            "--sk-context is still a placeholder; omit it to use server self"
        )

    if args.poll <= 0:
        parser.error("--poll must be positive")

    if args.reconnect <= 0:
        parser.error("--reconnect must be positive")

    return args


def obtain_token(args):
    if args.sk_token:
        LOG.info("Using SignalK token supplied by configuration")
        return args.sk_token

    access = SignalKAccess(
        host=args.sk_host,
        port=args.sk_port,
        secure=args.secure,
        config_dir=args.config_dir,
        description=args.access_description,
        poll_seconds=args.reconnect,
    )

    existing = access.load_token()
    if existing:
        LOG.info("Using stored SignalK device token")
        return existing

    LOG.info("No stored SignalK token; requesting device access")

    def requested(client_id, state, href):
        LOG.info(
            "SignalK access requested: clientId=%s state=%s href=%s",
            client_id,
            state,
            href,
        )

    def pending():
        LOG.warning(
            "SignalK access request pending. "
            "Approve '%s' in the SignalK Admin UI.",
            args.access_description,
        )

    def approved():
        LOG.info("SignalK access approved; token saved")

    token, _ = access.provision(
        on_requested=requested,
        on_pending=pending,
        on_approved=approved,
    )

    return token


def read_measurements(meter):
    """Read all known measurements, retaining successful reads."""
    readings = {}

    for name in meter.REGISTERS:
        try:
            readings[name] = meter.read(name)
        except Exception as exc:
            LOG.warning("SDM230 %s read failed: %s", name, exc)

    return readings


def connect_and_send_meta(client, args):
    LOG.info("Connecting to SignalK at %s", client.url)
    hello = client.connect()

    LOG.info(
        "SignalK hello: name=%s version=%s self=%s roles=%s",
        hello.get("name", "?"),
        hello.get("version", "?"),
        hello.get("self", "?"),
        hello.get("roles", "?"),
    )

    context = args.sk_context or hello.get("self")
    if not context:
        client.close()
        raise RuntimeError(
            "No SignalK context supplied and server hello contains no self"
        )

    client.send(
        build_meta(
            source=args.source,
            context=context,
        )
    )

    LOG.info("SignalK metadata sent for context %s", context)
    return context


def main():
    args = parse_args()

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    token = obtain_token(args)

    meter = SDM230(
        port=args.port,
        baud=args.baud,
        slave=args.slave,
        timeout=args.timeout,
    )

    sk = SignalKWebSocket(
        host=args.sk_host,
        port=args.sk_port,
        token=token,
        secure=args.secure,
    )

    context = None

    with meter:
        next_poll = time.monotonic()

        while True:
            if not sk.connected:
                try:
                    context = connect_and_send_meta(sk, args)
                except (
                    OSError,
                    ValueError,
                    websocket.WebSocketException,
                    RuntimeError,
                ) as exc:
                    LOG.warning("SignalK connection failed: %s", exc)
                    sk.close()

                    if args.once:
                        raise SystemExit(1)

                    time.sleep(args.reconnect)
                    continue

            readings = read_measurements(meter)

            if readings:
                try:
                    sk.send(
                        build_delta(
                            readings,
                            source=args.source,
                            context=context,
                        )
                    )
                    LOG.info(
                        "Sent %d SignalK values",
                        len(readings),
                    )
                except (
                    OSError,
                    websocket.WebSocketException,
                    RuntimeError,
                ) as exc:
                    LOG.warning("SignalK send failed: %s", exc)
                    sk.close()

                    if args.once:
                        raise SystemExit(1)

                    time.sleep(args.reconnect)
                    continue
            else:
                LOG.warning("No SDM230 measurements available")

            if args.once:
                break

            next_poll += args.poll
            delay = next_poll - time.monotonic()

            if delay > 0:
                time.sleep(delay)
            else:
                next_poll = time.monotonic()

    sk.close()


if __name__ == "__main__":
    main()
