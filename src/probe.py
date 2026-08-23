#!/usr/bin/env python3

import argparse

from sdm230 import SDM230


DISPLAY = [
    ("voltage",               "Voltage",              "V"),
    ("current",               "Current",              "A"),
    ("active_power",          "Active power",         "W"),
    ("apparent_power",        "Apparent power",       "VA"),
    ("reactive_power",        "Reactive power",       "VAr"),
    ("power_factor",          "Power factor",         ""),
    ("phase_angle",           "Phase angle",          "deg"),
    ("frequency",             "Frequency",            "Hz"),
    ("import_active_energy",  "Import active energy", "kWh"),
    ("export_active_energy",  "Export active energy", "kWh"),
    ("total_active_energy",   "Total active energy",  "kWh"),
]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Read measurements from an Eastron SDM230 Modbus RTU meter."
    )

    parser.add_argument(
        "--port",
        default=SDM230.DEFAULT_PORT,
        help=f"Serial port (default: {SDM230.DEFAULT_PORT})",
    )

    parser.add_argument(
        "--baud",
        type=int,
        default=SDM230.DEFAULT_BAUD,
        help=f"Baud rate (default: {SDM230.DEFAULT_BAUD})",
    )

    parser.add_argument(
        "--slave",
        type=int,
        default=SDM230.DEFAULT_SLAVE,
        help=f"Modbus slave address (default: {SDM230.DEFAULT_SLAVE})",
    )

    parser.add_argument(
        "--timeout",
        type=float,
        default=1.0,
        help="Serial response timeout in seconds (default: 1.0)",
    )

    return parser.parse_args()


def main():
    args = parse_args()

    meter = SDM230(
        port=args.port,
        baud=args.baud,
        slave=args.slave,
        timeout=args.timeout,
    )

    print(
        "SDM230 Modbus RTU probe\n"
        f"Port: {meter.port}   Slave: {meter.slave}   "
        f"{meter.baud} baud 8N1\n"
    )

    results = {}

    with meter:
        for name, _, _ in DISPLAY:
            try:
                results[name] = (meter.read(name), None)
            except Exception as exc:
                results[name] = (None, str(exc))

    print("SDM230 readings")
    print("-" * 52)

    for name, label, unit in DISPLAY:
        value, error = results[name]

        if error:
            print(f"{label:28s} ERROR: {error}")
        elif unit:
            print(f"{label:28s} {value:12.3f} {unit}")
        else:
            print(f"{label:28s} {value:12.3f}")


if __name__ == "__main__":
    main()
