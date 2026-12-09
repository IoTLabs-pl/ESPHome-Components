import esphome.codegen as cg
import esphome.config_validation as cv
from esphome import pins
from esphome.const import CONF_BUSY_PIN, CONF_FREQUENCY, CONF_RESET_PIN

from .radio import radio_ns
from .transceiver import register_transceiver, transceiver_schema

CONF_DIO1_PIN = "dio1_pin"
CONF_TCXO_VOLTAGE = "tcxo_voltage"
CONF_RF_SWITCH = "rf_switch"
CONF_USE_DCDC = "use_dcdc"
CONF_RX_BOOST = "rx_boost"
CONF_BANDWIDTH = "bandwidth"
CONF_BITRATE = "bitrate"
CONF_DEVIATION = "deviation"

TcxoVoltage = radio_ns.class_("SX1262").enum("TcxoVoltage", is_class=True)

TCXO_VOLTAGE = {
    "0mV": TcxoVoltage.NONE,
    "1600mV": TcxoVoltage.V1_6,
    "1700mV": TcxoVoltage.V1_7,
    "1800mV": TcxoVoltage.V1_8,
    "2200mV": TcxoVoltage.V2_2,
    "2400mV": TcxoVoltage.V2_4,
    "2700mV": TcxoVoltage.V2_7,
    "3000mV": TcxoVoltage.V3_0,
    "3300mV": TcxoVoltage.V3_3,
}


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
            },
        )
    )


async def to_code(config):
    var = await register_transceiver(config)

    await cg.add_pin(var.set_reset_pin, config[CONF_RESET_PIN])
    await cg.add_pin(var.set_dio1_pin, config[CONF_DIO1_PIN])
    await cg.add_pin(var.set_busy_pin, config[CONF_BUSY_PIN])
    cg.add(var.set_tcxo_voltage(config[CONF_TCXO_VOLTAGE]))
    cg.add(var.set_rf_switch(config[CONF_RF_SWITCH]))
    cg.add(var.set_use_dcdc(config[CONF_USE_DCDC]))
    cg.add(var.set_rx_boost(config[CONF_RX_BOOST]))
    cg.add(var.set_frequency(config[CONF_FREQUENCY]))
    cg.add(var.set_bandwidth(config[CONF_BANDWIDTH]))
    cg.add(var.set_bitrate(config[CONF_BITRATE]))
    cg.add(var.set_deviation(config[CONF_DEVIATION]))

    return var
