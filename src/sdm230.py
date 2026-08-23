#!/usr/bin/env python3

import serial
import struct


PORT = "/dev/serial0"
BAUD = 9600
SLAVE = 1

# SDM230 input-register offsets.
# Each value is a 32-bit IEEE-754 float occupying two Modbus registers.
REGISTERS = [
    (0,   "Voltage",               "V"),
    (6,   "Current",               "A"),
    (12,  "Active power",          "W"),
    (18,  "Apparent power",        "VA"),
    (24,  "Reactive power",        "VAr"),
    (30,  "Power factor",          ""),
    (36,  "Phase angle",           "deg"),
    (70,  "Frequency",             "Hz"),
    (72,  "Import active energy",  "kWh"),
    (74,  "Export active energy",  "kWh"),
    (342, "Total active energy",   "kWh"),
]


def modbus_crc(data):
    """Return the Modbus RTU CRC16 for data."""
    crc = 0xFFFF

    for byte in data:
        crc ^= byte

        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1

    return crc


def build_read_input_registers_request(register, count=2):
    """Build a Modbus RTU Read Input Registers (FC04) request."""
    request = bytes([
        SLAVE,
        0x04,
        (register >> 8) & 0xFF,
        register & 0xFF,
        (count >> 8) & 0xFF,
        count & 0xFF,
    ])

    crc = modbus_crc(request)
    return request + crc.to_bytes(2, "little")


def read_float(ser, register):
    """Read one 32-bit IEEE-754 float from an SDM230 input register."""
    request = build_read_input_registers_request(register)

    ser.reset_input_buffer()

    print(f"TX [{register:3d}]: {request.hex(' ')}")

    ser.write(request)
    ser.flush()

    # Normal FC04 response:
    #
    # slave
    # function
    # byte count
    # four data bytes
    # CRC low
    # CRC high
    #
    response = ser.read(9)

    print(f"RX [{register:3d}]: {response.hex(' ')}")

    if not response:
        raise RuntimeError("No response")

    if len(response) < 5:
        raise RuntimeError(
            f"Response too short ({len(response)} bytes)"
        )

    received_crc = int.from_bytes(response[-2:], "little")
    calculated_crc = modbus_crc(response[:-2])

    if received_crc != calculated_crc:
        raise RuntimeError(
            f"Bad CRC: received {received_crc:04X}, "
            f"calculated {calculated_crc:04X}"
        )

    if response[0] != SLAVE:
        raise RuntimeError(
            f"Unexpected slave address {response[0]}"
        )

    if response[1] & 0x80:
        exception = response[2]
        raise RuntimeError(
            f"Modbus exception {exception}"
        )

    if response[1] != 0x04:
        raise RuntimeError(
            f"Unexpected function code {response[1]:02X}"
        )

    if response[2] != 4:
        raise RuntimeError(
            f"Unexpected byte count {response[2]}"
        )

    return struct.unpack(">f", response[3:7])[0]


def main():
    print(
        "SDM230 Modbus RTU probe\n"
        f"Port: {PORT}   Slave: {SLAVE}   "
        f"{BAUD} baud 8N1\n"
    )

    with serial.Serial(
        PORT,
        baudrate=BAUD,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=1.0,
    ) as ser:

        results = []

        for register, name, unit in REGISTERS:
            try:
                value = read_float(ser, register)
                results.append((name, value, unit, None))
            except Exception as exc:
                results.append((name, None, unit, str(exc)))

            print()

    print("SDM230 readings")
    print("-" * 52)

    for name, value, unit, error in results:
        if error:
            print(f"{name:28s} ERROR: {error}")
        elif unit:
            print(f"{name:28s} {value:12.3f} {unit}")
        else:
            print(f"{name:28s} {value:12.3f}")


if __name__ == "__main__":
    main()
