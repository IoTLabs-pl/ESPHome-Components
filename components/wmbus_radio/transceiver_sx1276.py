from enum import IntEnum

import esphome.codegen as cg
from esphome import config_validation as cv
from esphome import pins
from esphome.const import CONF_FREQUENCY, CONF_IRQ_PIN, CONF_RESET_PIN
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

CONF_DIO1_PIN = "dio1_pin"
CONF_LNA_BOOST = "lna_boost"
CONF_BANDWIDTH = "bandwidth"
CONF_BITRATE = "bitrate"
CONF_DEVIATION = "deviation"

F_OSC = 32_000_000


class Register(IntEnum):
    BITRATE_MSB = 0x02
    FDEV_MSB = 0x04
    FRF_MSB = 0x06
    LNA = 0x0C
    RX_CONFIG = 0x0D
    RSSI_CONFIG = 0x0E
    RX_BW = 0x12
    PREAMBLE_DETECT = 0x1F
    OSC = 0x24
    PREAMBLE_MSB = 0x25
    SYNC_CONFIG = 0x27
    PACKET_CONFIG1 = 0x30
    PAYLOAD_LENGTH = 0x32
    DIO_MAPPING1 = 0x40
    BITRATE_FRAC = 0x5D


def _frequency_word(target: float) -> int:
    return quantize(
        "SX1276",
        "frequency",
        target,
        lambda value: int(value * (1 << 19) / F_OSC),
        lambda value: value * F_OSC / (1 << 19),
    )


def _bitrate_word(target: float) -> int:
    return quantize(
        "SX1276",
        "bitrate",
        target,
        lambda value: int(F_OSC * 16 / value),
        lambda value: F_OSC * 16 / value,
    )


def _bandwidth_encoding(target: float) -> int:
    return nearest(
        "SX1276",
        "bandwidth",
        target,
        (
            (
                F_OSC / (mantissa * (1 << (exponent + 2))),
                (mantissa_code << 3) | exponent,
            )
            for exponent in range(8)
            for mantissa_code, mantissa in enumerate((16, 20, 24))
        ),
    )[0]


def _deviation_word(target: float) -> int:
    return quantize(
        "SX1276",
        "frequency deviation",
        target,
        lambda value: int(value * (1 << 19) / F_OSC),
        lambda value: value * F_OSC / (1 << 19),
    )


def registers(config: ConfigType):
    frequency = _frequency_word(config[CONF_FREQUENCY])
    bandwidth = _bandwidth_encoding(config[CONF_BANDWIDTH])
    bitrate = _bitrate_word(config[CONF_BITRATE])
    deviation = _deviation_word(config[CONF_DEVIATION])
    return [
        (Register.FRF_MSB, frequency >> 16),
        (Register.FRF_MSB + 1, (frequency >> 8) & 0xFF),
        (Register.FRF_MSB + 2, frequency & 0xFF),
        (Register.RX_BW, bandwidth),
        (Register.RX_BW + 1, bandwidth),
        (Register.FDEV_MSB, deviation >> 8),
        (Register.FDEV_MSB + 1, deviation & 0xFF),
        (Register.BITRATE_FRAC, bitrate & 0x0F),
        (Register.BITRATE_MSB, (bitrate >> 12) & 0xFF),
        (Register.BITRATE_MSB + 1, (bitrate >> 4) & 0xFF),
        (Register.PREAMBLE_MSB, 0),
        (Register.PREAMBLE_MSB + 1, 4),
        (Register.PREAMBLE_DETECT, 0xAA),
        (Register.RX_CONFIG, 0x1E),
        (Register.LNA, 0x23 if config[CONF_LNA_BOOST] else 0x20),
        (Register.OSC, 0x07),
        (Register.SYNC_CONFIG, 0x31),
        (Register.SYNC_CONFIG + 1, 0x54),
        (Register.SYNC_CONFIG + 2, 0x3D),
        (Register.PACKET_CONFIG1, 0),
        (Register.PAYLOAD_LENGTH, 0),
        (Register.DIO_MAPPING1, 0x10),
        (Register.RSSI_CONFIG, 0x07),
    ]


def config_schema(radio_type, radio_schema):
    return cv.All(
        cv.rename_key(
            CONF_IRQ_PIN,
            CONF_DIO1_PIN,
            removed_in="2027.3.0",
            component="wmbus_radio",
        ),
        radio_schema.extend(
            transceiver_schema(
                radio_type,
                {
                    cv.Required(CONF_RESET_PIN): pins.internal_gpio_output_pin_schema,
                    cv.Required(CONF_DIO1_PIN): pins.internal_gpio_input_pin_schema,
                    cv.Optional(CONF_LNA_BOOST, default=False): cv.boolean,
                    cv.Optional(CONF_FREQUENCY, default="868.95MHz"): cv.All(
                        cv.frequency, cv.Range(min=137e6, max=1020e6)
                    ),
                    cv.Optional(CONF_BANDWIDTH, default="125kHz"): cv.All(
                        cv.frequency, cv.Range(min=2_600, max=500_000)
                    ),
                    cv.Optional(CONF_BITRATE, default="100kbps"): cv.All(
                        cv.bps, cv.Range(min=1_200, max=300_000)
                    ),
                    cv.Optional(CONF_DEVIATION, default="50kHz"): cv.All(
                        cv.frequency, cv.Range(min=0, max=200_000)
                    ),
                    cv.Optional(CONF_REGISTERS, default=[]): register_schema(
                        "SX1276", 0x7F
                    ),
                },
            )
        ),
    )


async def to_code(config: ConfigType):
    var = await register_transceiver(config)

    await cg.add_pin(var.set_reset_pin, config[CONF_RESET_PIN])
    await cg.add_pin(var.set_dio1_pin, config[CONF_DIO1_PIN])
    set_static_registers(
        var,
        config[CONF_REGISTERS_ID],
        merge_registers(registers(config), config[CONF_REGISTERS]),
    )

    return var
