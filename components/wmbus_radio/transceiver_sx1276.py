import esphome.codegen as cg
from esphome import config_validation as cv
from esphome import pins
from esphome.const import CONF_FREQUENCY, CONF_IRQ_PIN, CONF_RESET_PIN

from .transceiver import register_transceiver, transceiver_schema

CONF_DIO1_PIN = "dio1_pin"
CONF_LNA_BOOST = "lna_boost"
CONF_BANDWIDTH = "bandwidth"
CONF_BITRATE = "bitrate"
CONF_DEVIATION = "deviation"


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
                },
            )
        ),
    )


async def to_code(config):
    var = await register_transceiver(config)

    await cg.add_pin(var.set_reset_pin, config[CONF_RESET_PIN])
    await cg.add_pin(var.set_dio1_pin, config[CONF_DIO1_PIN])
    cg.add(var.set_lna_boost(config[CONF_LNA_BOOST]))
    cg.add(var.set_frequency(config[CONF_FREQUENCY]))
    cg.add(var.set_bandwidth(config[CONF_BANDWIDTH]))
    cg.add(var.set_bitrate(config[CONF_BITRATE]))
    cg.add(var.set_deviation(config[CONF_DEVIATION]))

    return var
