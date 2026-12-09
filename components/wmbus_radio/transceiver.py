import logging

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import spi
from esphome.const import CONF_VALUE
from esphome.types import ConfigType

from .radio import radio_ns

CONF_RADIO_ID = "radio_id"
CONF_RADIO_TYPE = "radio_type"
CONF_REGISTER = "register"
CONF_REGISTERS = "registers"
CONF_REGISTERS_ID = "registers_id"

RegisterValue = radio_ns.struct("RegisterValue")
_LOGGER = logging.getLogger(__name__)


def quantize(radio, name, target, encode, decode):
    encoded = encode(target)
    actual = decode(encoded)
    if target != actual:
        _LOGGER.warning(
            "%s %s requested as %.3f, but it can only be configured as %.3f",
            radio,
            name,
            target,
            actual,
        )
    return encoded


def nearest(radio, name, target, candidates):
    actual, *encoded = min(candidates, key=lambda item: abs(item[0] - target))
    if target != actual:
        _LOGGER.warning(
            "%s %s requested as %.3f, but the nearest value is %.3f",
            radio,
            name,
            target,
            actual,
        )
    return tuple(encoded)


def register_schema(name: str, max_address: int):
    schema = cv.Schema(
        {
            cv.Required(CONF_REGISTER): cv.All(
                cv.hex_int, cv.Range(min=0, max=max_address)
            ),
            cv.Required(CONF_VALUE): cv.hex_uint8_t,
        }
    )

    def validate(value: object):
        registers = cv.ensure_list(schema)(value)
        if len(registers) != len({entry[CONF_REGISTER] for entry in registers}):
            raise cv.Invalid(f"{name} registers must be unique")
        return registers

    return validate


def merge_registers(registers, overrides):
    result = dict(registers)
    result.update(
        (entry[CONF_REGISTER], entry[CONF_VALUE]) for entry in overrides
    )
    return list(result.items())


def set_static_registers(var, registers_id, registers):
    entries = [
        cg.StructInitializer(
            RegisterValue, ("address", address), ("value", value)
        )
        for address, value in registers
    ]
    array = cg.static_const_array(registers_id, cg.ArrayInitializer(*entries))
    cg.add(var.set_registers(array, len(entries)))


def transceiver_schema(trx_name, schema, registers_type=RegisterValue):
    return (
        cv.Schema(
            {
                cv.GenerateID(CONF_RADIO_ID): cv.declare_id(
                    radio_ns.class_(
                        trx_name,
                        radio_ns.class_("Transceiver"),
                        spi.SPIDevice,
                        cg.Component,
                    )
                ),
                cv.GenerateID(CONF_REGISTERS_ID): cv.declare_id(registers_type),
            }
        )
        .extend(spi.spi_device_schema())
        .extend(cv.COMPONENT_SCHEMA)
        .extend(schema)
    )


async def register_transceiver(config: ConfigType):
    cg.add(cg.LineComment("wM-Bus Transceiver"))

    var = await cg.register_component(cg.new_Pvariable(config[CONF_RADIO_ID]), config)

    await spi.register_spi_device(var, config)

    return var
