from enum import IntEnum

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome import pins
from esphome.const import CONF_BUSY_PIN, CONF_FREQUENCY, CONF_RESET_PIN
from esphome.types import ConfigType

from .radio import radio_ns
from .transceiver import (
    CONF_REGISTERS_ID,
    CONF_REGISTERS,
    merge_registers,
    nearest,
    quantize,
    register_schema,
    register_transceiver,
    transceiver_schema,
)

CONF_DIO1_PIN = "dio1_pin"
CONF_TCXO_VOLTAGE = "tcxo_voltage"
CONF_RF_SWITCH = "rf_switch"
CONF_USE_DCDC = "use_dcdc"
CONF_RX_BOOST = "rx_boost"
CONF_BANDWIDTH = "bandwidth"
CONF_BITRATE = "bitrate"
CONF_DEVIATION = "deviation"

F_XTAL = 32_000_000
SetupByte = radio_ns.class_("SX1262SetupByte")


class Opcode(IntEnum):
    SET_DIO_IRQ_PARAMS = 0x08
    WRITE_REGISTER = 0x0D
    SET_STANDBY = 0x80
    SET_RF_FREQUENCY = 0x86
    CALIBRATE = 0x89
    SET_PACKET_TYPE = 0x8A
    SET_MODULATION_PARAMS = 0x8B
    SET_PACKET_PARAMS = 0x8C
    SET_BUFFER_BASE_ADDRESS = 0x8F
    SET_REGULATOR_MODE = 0x96
    SET_DIO3_AS_TCXO_CTRL = 0x97
    CALIBRATE_IMAGE = 0x98
    SET_DIO2_AS_RF_SWITCH_CTRL = 0x9D


class Register(IntEnum):
    SYNC_WORD_0 = 0x06C0
    RX_GAIN = 0x08AC


TCXO_VOLTAGE = {
    "0mV": 0xFF,
    "1600mV": 0x00,
    "1700mV": 0x01,
    "1800mV": 0x02,
    "2200mV": 0x03,
    "2400mV": 0x04,
    "2700mV": 0x05,
    "3000mV": 0x06,
    "3300mV": 0x07,
}

RX_BANDWIDTHS = (
    (4_800, 0x1F),
    (5_800, 0x17),
    (7_300, 0x0F),
    (9_700, 0x1E),
    (11_700, 0x16),
    (14_600, 0x0E),
    (19_500, 0x1D),
    (23_400, 0x15),
    (29_300, 0x0D),
    (39_000, 0x1C),
    (46_900, 0x14),
    (58_600, 0x0C),
    (78_200, 0x1B),
    (93_800, 0x13),
    (117_300, 0x0B),
    (156_200, 0x1A),
    (187_200, 0x12),
    (234_300, 0x0A),
    (312_000, 0x19),
    (373_600, 0x11),
    (467_000, 0x09),
)


def _bytes(value, size):
    return list(value.to_bytes(size, "big"))


def _frequency_word(target: float) -> int:
    return quantize(
        "SX1262",
        "frequency",
        target,
        lambda value: int(value * (1 << 25) / F_XTAL),
        lambda value: value * F_XTAL / (1 << 25),
    )


def _bandwidth_code(target: float) -> int:
    return nearest("SX1262", "bandwidth", target, RX_BANDWIDTHS)[0]


def _bitrate_word(target: float) -> int:
    return quantize(
        "SX1262",
        "bitrate",
        target,
        lambda value: int(32 * F_XTAL / value),
        lambda value: 32 * F_XTAL / value,
    )


def _deviation_word(target: float) -> int:
    return quantize(
        "SX1262",
        "frequency deviation",
        target,
        lambda value: round(value * (1 << 25) / F_XTAL),
        lambda value: value * F_XTAL / (1 << 25),
    )


def _register_command(address, value):
    return Opcode.WRITE_REGISTER, _bytes(address, 2) + [value]


def setup_commands(config: ConfigType):
    before = [(Opcode.SET_STANDBY, [0x00])]
    if config[CONF_TCXO_VOLTAGE] != 0xFF:
        before.append(
            (
                Opcode.SET_DIO3_AS_TCXO_CTRL,
                [config[CONF_TCXO_VOLTAGE], 0x00, 0x01, 0x40],
            )
        )
    before.extend(
        [
            (Opcode.CALIBRATE, [0x7F]),
            (Opcode.CALIBRATE_IMAGE, [0xD7, 0xDB]),
        ]
    )

    frequency = _frequency_word(config[CONF_FREQUENCY])
    bandwidth = _bandwidth_code(config[CONF_BANDWIDTH])
    bitrate = _bitrate_word(config[CONF_BITRATE])
    deviation = _deviation_word(config[CONF_DEVIATION])
    after = []
    if config[CONF_RF_SWITCH]:
        after.append((Opcode.SET_DIO2_AS_RF_SWITCH_CTRL, [0x01]))
    after.extend(
        [
            (Opcode.SET_REGULATOR_MODE, [int(config[CONF_USE_DCDC])]),
            (Opcode.SET_PACKET_TYPE, [0x00]),
            (Opcode.SET_RF_FREQUENCY, _bytes(frequency, 4)),
            (
                Opcode.SET_MODULATION_PARAMS,
                _bytes(bitrate, 3)
                + [0x09, bandwidth]
                + _bytes(deviation, 3),
            ),
            (
                Opcode.SET_PACKET_PARAMS,
                [0x00, 0x10, 0x04, 0x10, 0x00, 0x00, 0xFF, 0x01, 0x00],
            ),
            (Opcode.SET_BUFFER_BASE_ADDRESS, [0x00, 0x00]),
            _register_command(Register.SYNC_WORD_0, 0x54),
            _register_command(Register.SYNC_WORD_0 + 1, 0x3D),
            _register_command(
                Register.RX_GAIN, 0x96 if config[CONF_RX_BOOST] else 0x94
            ),
            (
                Opcode.SET_DIO_IRQ_PARAMS,
                [0x00, 0x08, 0x00, 0x08, 0x00, 0x00, 0x00, 0x00],
            ),
        ]
    )
    return before, after


def _set_static_commands(var, registers_id, before, after):
    before = [
        byte
        for opcode, data in before
        for byte in (len(data), opcode, *data)
    ]
    after = [
        byte for opcode, data in after for byte in (len(data), opcode, *data)
    ]
    data = cg.static_const_array(
        registers_id, cg.ArrayInitializer(*(before + after))
    )
    cg.add(var.set_setup_commands(data, len(before) + len(after), len(before)))


def config_schema(radio_type, radio_schema):
    return radio_schema.extend(
        transceiver_schema(
            radio_type,
            {
                cv.Required(CONF_RESET_PIN): pins.internal_gpio_output_pin_schema,
                cv.Required(CONF_DIO1_PIN): pins.internal_gpio_input_pin_schema,
                cv.Required(CONF_BUSY_PIN): pins.internal_gpio_input_pin_schema,
                cv.Optional(CONF_TCXO_VOLTAGE, default="0V"): cv.All(
                    cv.voltage,
                    lambda volts: f"{round(volts * 1000)}mV",
                    cv.enum(TCXO_VOLTAGE),
                ),
                cv.Optional(CONF_RF_SWITCH, default=False): cv.boolean,
                cv.Optional(CONF_USE_DCDC, default=True): cv.boolean,
                cv.Optional(CONF_RX_BOOST, default=False): cv.boolean,
                cv.Optional(CONF_FREQUENCY, default="868.95MHz"): cv.All(
                    cv.frequency, cv.Range(min=150e6, max=960e6)
                ),
                cv.Optional(CONF_BANDWIDTH, default="234.3kHz"): cv.All(
                    cv.frequency, cv.Range(min=4_800, max=467_000)
                ),
                cv.Optional(CONF_BITRATE, default="100kbps"): cv.All(
                    cv.bps, cv.Range(min=600, max=300_000)
                ),
                cv.Optional(CONF_DEVIATION, default="50kHz"): cv.All(
                    cv.frequency, cv.Range(min=600, max=200_000)
                ),
                cv.Optional(CONF_REGISTERS, default=[]): register_schema(
                    "SX1262", 0xFFFF
                ),
            },
            registers_type=SetupByte,
        )
    )


async def to_code(config: ConfigType):
    var = await register_transceiver(config)

    await cg.add_pin(var.set_reset_pin, config[CONF_RESET_PIN])
    await cg.add_pin(var.set_dio1_pin, config[CONF_DIO1_PIN])
    await cg.add_pin(var.set_busy_pin, config[CONF_BUSY_PIN])
    cg.add(var.set_tcxo_voltage(config[CONF_TCXO_VOLTAGE]))
    cg.add(var.set_rf_switch(config[CONF_RF_SWITCH]))
    cg.add(var.set_use_dcdc(config[CONF_USE_DCDC]))
    cg.add(var.set_rx_boost(config[CONF_RX_BOOST]))
    before, after = setup_commands(config)
    overrides = merge_registers([], config[CONF_REGISTERS])
    after.extend(_register_command(address, value) for address, value in overrides)
    _set_static_commands(var, config[CONF_REGISTERS_ID], before, after)

    return var
