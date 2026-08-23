import json
import math


JOULES_PER_KWH = 3_600_000.0

PATHS = {
    "voltage": "electrical.ev.voltage",
    "current": "electrical.ev.current",
    "active_power": "electrical.ev.realPower",
    "apparent_power": "electrical.ev.apparentPower",
    "reactive_power": "electrical.ev.reactivePower",
    "power_factor": "electrical.ev.powerFactor",
    "phase_angle": "electrical.ev.phaseAngle",
    "frequency": "electrical.ev.frequency",
    "import_active_energy": "electrical.ev.energy.import",
    "export_active_energy": "electrical.ev.energy.export",
    "total_active_energy": "electrical.ev.energy.total",
}

META = {
    "electrical.ev.voltage": {
        "units": "V",
        "description": "EV circuit voltage",
        "displayName": "EV Voltage",
        "shortName": "EV V",
        "timeout": 5.0,
    },
    "electrical.ev.current": {
        "units": "A",
        "description": "EV circuit current",
        "displayName": "EV Current",
        "shortName": "EV A",
        "timeout": 5.0,
    },
    "electrical.ev.realPower": {
        "units": "W",
        "description": "EV circuit real power",
        "displayName": "EV Power",
        "shortName": "EV P",
        "timeout": 5.0,
    },
    "electrical.ev.apparentPower": {
        "units": "VA",
        "description": "EV circuit apparent power",
        "displayName": "EV Apparent Power",
        "shortName": "EV VA",
        "timeout": 5.0,
    },
    "electrical.ev.reactivePower": {
        "units": "VAr",
        "description": "EV circuit reactive power",
        "displayName": "EV Reactive Power",
        "shortName": "EV VAr",
        "timeout": 5.0,
    },
    "electrical.ev.powerFactor": {
        "description": "EV circuit power factor",
        "displayName": "EV Power Factor",
        "shortName": "EV PF",
        "timeout": 5.0,
    },
    "electrical.ev.phaseAngle": {
        "units": "rad",
        "description": "EV circuit phase angle",
        "displayName": "EV Phase Angle",
        "shortName": "EV Angle",
        "timeout": 5.0,
    },
    "electrical.ev.frequency": {
        "units": "Hz",
        "description": "EV circuit AC frequency",
        "displayName": "EV Frequency",
        "shortName": "EV Hz",
        "timeout": 5.0,
    },
    "electrical.ev.energy.import": {
        "units": "J",
        "description": "Imported electrical energy on EV circuit",
        "displayName": "EV Import Energy",
        "shortName": "EV Ein",
        "timeout": 60.0,
    },
    "electrical.ev.energy.export": {
        "units": "J",
        "description": "Exported electrical energy on EV circuit",
        "displayName": "EV Export Energy",
        "shortName": "EV Eout",
        "timeout": 60.0,
    },
    "electrical.ev.energy.total": {
        "units": "J",
        "description": "Total active electrical energy on EV circuit",
        "displayName": "EV Total Energy",
        "shortName": "EV Etot",
        "timeout": 60.0,
    },
}


def _signalk_value(name, value):
    if name == "phase_angle":
        return math.radians(value)

    if name in {
        "import_active_energy",
        "export_active_energy",
        "total_active_energy",
    }:
        return value * JOULES_PER_KWH

    return value


def _update(source, context=None):
    update = {"$source": source}
    doc = {"updates": [update]}

    if context:
        doc["context"] = context

    return doc, update


def build_delta(readings, source="sdm230", context=None):
    doc, update = _update(source, context)

    values = []
    for name, value in readings.items():
        path = PATHS.get(name)
        if path is None:
            continue

        values.append({
            "path": path,
            "value": _signalk_value(name, value),
        })

    update["values"] = values
    return doc


def build_meta(source="sdm230", context=None):
    doc, update = _update(source, context)

    update["meta"] = [
        {"path": path, "value": value}
        for path, value in META.items()
    ]

    return doc


def delta_json(readings, source="sdm230", context=None):
    return json.dumps(
        build_delta(readings, source, context),
        indent=2,
    )


def meta_json(source="sdm230", context=None):
    return json.dumps(
        build_meta(source, context),
        indent=2,
    )
