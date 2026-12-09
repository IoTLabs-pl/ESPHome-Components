import esphome.codegen as cg
import esphome.config_validation as cv
from esphome import pins
from esphome.const import CONF_FREQUENCY

from .radio import radio_ns
from .transceiver import register_transceiver, transceiver_schema

CONF_GDO0_PIN = "gdo0_pin"
CONF_GDO2_PIN = "gdo2_pin"
CONF_BANDWIDTH = "bandwidth"
CONF_BITRATE = "bitrate"
CONF_DEVIATION = "deviation"

Register = radio_ns.class_("CC1101").enum("Register", is_class=True)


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
                },
            )
        ),
        cv.has_exactly_one_key(CONF_GDO0_PIN, CONF_GDO2_PIN),
    )


async def to_code(config):
    var = await register_transceiver(config)

    await cg.add_pin(
        lambda pin: var.set_gdo_pin(pin, Register.IOCFG0), config.get(CONF_GDO0_PIN)
    )
    await cg.add_pin(
        lambda pin: var.set_gdo_pin(pin, Register.IOCFG2), config.get(CONF_GDO2_PIN)
    )
    cg.add(var.set_frequency(config[CONF_FREQUENCY]))
    cg.add(var.set_bandwidth(config[CONF_BANDWIDTH]))
    cg.add(var.set_bitrate(config[CONF_BITRATE]))
    cg.add(var.set_deviation(config[CONF_DEVIATION]))

    return var
