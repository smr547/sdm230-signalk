#!/usr/bin/env python3

import serial
import struct
import time


class SDM230:
    """Eastron SDM230 Modbus RTU energy meter."""

    DEFAULT_PORT = "/dev/serial0"
    DEFAULT_BAUD = 9600
    DEFAULT_SLAVE = 1

    REGISTERS = {
        "voltage": 0,
        "current": 6,
        "active_power": 12,
        "apparent_power": 18,
        "reactive_power": 24,
        "power_factor": 30,
        "phase_angle": 36,
        "frequency": 70,
        "import_active_energy": 72,
        "export_active_energy": 74,
        "total_active_energy": 342,
    }

    def __init__(self, port=DEFAULT_PORT, baud=DEFAULT_BAUD,
                 slave=DEFAULT_SLAVE, timeout=1.0,
                 retries=1, inter_request_delay=0.01):
        if not 1 <= slave <= 247:
            raise ValueError(
                f"Modbus slave address must be 1..247, got {slave}"
            )
        if baud <= 0:
            raise ValueError(f"Baud rate must be positive, got {baud}")
        if timeout <= 0:
            raise ValueError(f"Timeout must be positive, got {timeout}")
        if retries < 0:
            raise ValueError(f"Retries must be >= 0, got {retries}")
        if inter_request_delay < 0:
            raise ValueError(
                f"Inter-request delay must be >= 0, got {inter_request_delay}"
            )

        self.port = port
        self.baud = baud
        self.slave = slave
        self.timeout = timeout
        self.retries = retries
        self.inter_request_delay = inter_request_delay
        self._serial = None
        self._last_request_time = None

    def open(self):
        if self._serial is not None:
            return

        self._serial = serial.Serial(
            self.port,
            baudrate=self.baud,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=self.timeout,
        )

    def close(self):
        if self._serial is not None:
            self._serial.close()
            self._serial = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    @staticmethod
    def modbus_crc(data):
        crc = 0xFFFF

        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1

        return crc

    def _build_read_input_registers_request(self, register, count=2):
        request = bytes([
            self.slave,
            0x04,
            (register >> 8) & 0xFF,
            register & 0xFF,
            (count >> 8) & 0xFF,
            count & 0xFF,
        ])

        crc = self.modbus_crc(request)
        return request + crc.to_bytes(2, "little")

    def _wait_for_inter_request_gap(self):
        if self._last_request_time is None:
            return
        remaining = (
            self.inter_request_delay
            - (time.monotonic() - self._last_request_time)
        )
        if remaining > 0:
            time.sleep(remaining)

    def _read_float_once(self, register):
        if self._serial is None:
            raise RuntimeError("SDM230 serial port is not open")

        request = self._build_read_input_registers_request(register)

        self._wait_for_inter_request_gap()
        self._serial.reset_input_buffer()
        self._serial.write(request)
        self._serial.flush()
        self._last_request_time = time.monotonic()

        response = self._serial.read(9)

        if not response:
            raise RuntimeError("No response")

        if len(response) < 5:
            raise RuntimeError(
                f"Response too short ({len(response)} bytes)"
            )

        received_crc = int.from_bytes(response[-2:], "little")
        calculated_crc = self.modbus_crc(response[:-2])

        if received_crc != calculated_crc:
            raise RuntimeError(
                f"Bad CRC: received {received_crc:04X}, "
                f"calculated {calculated_crc:04X}"
            )

        if response[0] != self.slave:
            raise RuntimeError(
                f"Unexpected slave address {response[0]}"
            )

        if response[1] & 0x80:
            raise RuntimeError(f"Modbus exception {response[2]}")

        if response[1] != 0x04:
            raise RuntimeError(
                f"Unexpected function code {response[1]:02X}"
            )

        if response[2] != 4:
            raise RuntimeError(
                f"Unexpected byte count {response[2]}"
            )

        return struct.unpack(">f", response[3:7])[0]

    def read_float(self, register):
        for attempt in range(self.retries + 1):
            try:
                return self._read_float_once(register)
            except RuntimeError:
                if attempt >= self.retries:
                    raise

    def read(self, name):
        try:
            register = self.REGISTERS[name]
        except KeyError:
            raise ValueError(
                f"Unknown SDM230 measurement: {name}"
            ) from None

        return self.read_float(register)

    def read_all(self):
        return {
            name: self.read_float(register)
            for name, register in self.REGISTERS.items()
        }
