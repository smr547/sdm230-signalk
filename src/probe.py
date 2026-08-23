#!/usr/bin/env python3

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


def main():
    meter = SDM230()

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
