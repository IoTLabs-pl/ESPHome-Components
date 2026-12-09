from enum import IntEnum

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome import pins
from esphome.const import CONF_FREQUENCY
from esphome.types import ConfigType

from .transceiver import (
    CONF_REGISTERS_ID,
    CONF_REGISTERS,
    merge_registers,
    nearest,
    quantize,
    register_schema,
    register_transceiver,
    set_static_registers,
    transceiver_schema,
)

CONF_GDO0_PIN = "gdo0_pin"
CONF_GDO2_PIN = "gdo2_pin"
CONF_BANDWIDTH = "bandwidth"
CONF_BITRATE = "bitrate"
CONF_DEVIATION = "deviation"

F_XOSC = 26_000_000


class Register(IntEnum):
    IOCFG2 = 0x00
    IOCFG0 = 0x02
    SYNC1 = 0x04
    PKTCTRL1 = 0x07
    FSCTRL1 = 0x0B
    FREQ2 = 0x0D
    MDMCFG4 = 0x10
    DEVIATN = 0x15
    MCSM0 = 0x18
    FREND1 = 0x21
    FSCAL3 = 0x23
    TEST2 = 0x2C


def _frequency_word(target: float) -> int:
    return quantize(
        "CC1101",
        "frequency",
        target,
        lambda value: int(value * (1 << 16) / F_XOSC),
        lambda value: value * F_XOSC / (1 << 16),
    )


def _bitrate_encoding(target: float) -> tuple[int, int]:
    return nearest(
        "CC1101",
        "bitrate",
        target,
        (
            (
                (256 + mantissa) * (1 << exponent) * F_XOSC / (1 << 28),
                exponent,
                mantissa,
            )
            for exponent in range(16)
            for mantissa in range(256)
        ),
    )


def _bandwidth_encoding(target: float) -> tuple[int, int]:
    return nearest(
        "CC1101",
        "bandwidth",
        target,
        (
            (
                F_XOSC / (8 * (4 + mantissa) * (1 << exponent)),
                exponent,
                mantissa,
            )
            for exponent in range(4)
            for mantissa in range(4)
        ),
    )


def _deviation_encoding(target: float) -> tuple[int, int]:
    return nearest(
        "CC1101",
        "frequency deviation",
        target,
        (
            (
                F_XOSC / (1 << 17) * (8 + mantissa) * (1 << exponent),
                exponent,
                mantissa,
            )
            for exponent in range(8)
            for mantissa in range(8)
        ),
    )


def registers(config: ConfigType):
    frequency = _frequency_word(config[CONF_FREQUENCY])
    bandwidth_exponent, bandwidth_mantissa = _bandwidth_encoding(
        config[CONF_BANDWIDTH]
    )
    bitrate_exponent, bitrate_mantissa = _bitrate_encoding(config[CONF_BITRATE])
    deviation_exponent, deviation_mantissa = _deviation_encoding(
        config[CONF_DEVIATION]
    )
    gdo_register = Register.IOCFG2 if CONF_GDO2_PIN in config else Register.IOCFG0
    gdo_registers = [
        (Register.IOCFG2, 0x2E),
        (Register.IOCFG2 + 1, 0x2E),
        (Register.IOCFG0, 0x2E),
    ]
    gdo_registers[gdo_register] = (gdo_register, 0x06)
    return [
        *gdo_registers,
        (Register.SYNC1, 0x54),
        (Register.SYNC1 + 1, 0x3D),
        (Register.PKTCTRL1, 0x00),
        (Register.PKTCTRL1 + 1, 0x02),
        (Register.FREQ2, frequency >> 16),
        (Register.FREQ2 + 1, (frequency >> 8) & 0xFF),
        (Register.FREQ2 + 2, frequency & 0xFF),
        (
            Register.MDMCFG4,
            (bandwidth_exponent << 6)
            | (bandwidth_mantissa << 4)
            | bitrate_exponent,
        ),
        (Register.MDMCFG4 + 1, bitrate_mantissa),
        (Register.MDMCFG4 + 2, 0x06),
        (
            Register.DEVIATN,
            (deviation_exponent << 4) | deviation_mantissa,
        ),
        (Register.MCSM0, 0x18),
        (Register.MCSM0 + 1, 0x2E),
        (Register.MCSM0 + 2, 0xBF),
        (Register.MCSM0 + 3, 0x43),
        (Register.MCSM0 + 4, 0x09),
        (Register.MCSM0 + 5, 0xB5),
        (Register.FSCTRL1, 0x08),
        (Register.FREND1, 0xB6),
        (Register.FSCAL3, 0xEA),
        (Register.FSCAL3 + 1, 0x2A),
        (Register.FSCAL3 + 2, 0x00),
        (Register.FSCAL3 + 3, 0x1F),
        (Register.TEST2, 0x81),
        (Register.TEST2 + 1, 0x35),
        (Register.TEST2 + 2, 0x09),
    ]


def config_schema(radio_type, radio_schema):
    return cv.All(
        radio_schema.extend(
            transceiver_schema(
                radio_type,
                {
                    cv.Optional(CONF_GDO0_PIN): pins.internal_gpio_input_pin_schema,
                    cv.Optional(CONF_GDO2_PIN): pins.internal_gpio_input_pin_schema,
                    cv.Optional(CONF_FREQUENCY, default="868.95MHz"): cv.All(
                        cv.frequency, cv.Range(min=300e6, max=928e6)
                    ),
                    cv.Optional(CONF_BANDWIDTH, default="232.143kHz"): cv.All(
                        cv.frequency, cv.Range(min=58_000, max=813_000)
                    ),
                    cv.Optional(CONF_BITRATE, default="100kbps"): cv.All(
                        cv.bps, cv.Range(min=24, max=500_000)
                    ),
                    cv.Optional(CONF_DEVIATION, default="50.8kHz"): cv.All(
                        cv.frequency, cv.Range(min=1_500, max=381_000)
                    ),
                    cv.Optional(CONF_REGISTERS, default=[]): register_schema(
                        "CC1101", 0x2E
                    ),
                },
            )
        ),
        cv.has_exactly_one_key(CONF_GDO0_PIN, CONF_GDO2_PIN),
    )


async def to_code(config: ConfigType):
    var = await register_transceiver(config)

    await cg.add_pin(
        lambda pin: var.set_gdo_pin(pin, True), config.get(CONF_GDO0_PIN)
    )
    await cg.add_pin(
        lambda pin: var.set_gdo_pin(pin, False), config.get(CONF_GDO2_PIN)
    )
    set_static_registers(
        var,
        config[CONF_REGISTERS_ID],
        merge_registers(registers(config), config[CONF_REGISTERS]),
    )

    return var
