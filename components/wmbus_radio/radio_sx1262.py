import esphome.codegen as cg
import esphome.config_validation as cv
from esphome import pins
from esphome.components import spi
from esphome.const import CONF_BUSY_PIN, CONF_RESET_PIN

from .radio import radio_ns

CONF_DIO1_PIN = "dio1_pin"
CONF_DRIVER_ID = "driver_id"
CONF_TCXO_VOLTAGE = "tcxo_voltage"
CONF_RF_SWITCH = "rf_switch"
CONF_USE_DCDC = "use_dcdc"
CONF_RX_BOOST = "rx_boost"

SOURCE_FILES = ("radio_sx1262.h", "radio_sx1262.cpp")

SX1262 = radio_ns.class_("SX1262", cg.Component, spi.SPIDevice)
TcxoVoltage = SX1262.enum("TcxoVoltage", is_class=True)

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


def config_schema(radio_schema):
    return (
        radio_schema.extend(
            {
                cv.GenerateID(CONF_DRIVER_ID): cv.declare_id(SX1262),
                cv.Required(CONF_RESET_PIN): pins.internal_gpio_output_pin_schema,
                cv.Required(CONF_BUSY_PIN): pins.internal_gpio_input_pin_schema,
                cv.Required(CONF_DIO1_PIN): pins.internal_gpio_input_pin_schema,
                cv.Optional(CONF_TCXO_VOLTAGE, default="0V"): cv.All(
                    cv.voltage,
                    lambda volts: f"{round(volts * 1000)}mV",
                    cv.enum(TCXO_VOLTAGE),
                ),
                cv.Optional(CONF_RF_SWITCH, default=False): cv.boolean,
                cv.Optional(CONF_USE_DCDC, default=True): cv.boolean,
                cv.Optional(CONF_RX_BOOST, default=False): cv.boolean,
            }
        )
        .extend(spi.spi_device_schema(cs_pin_required=True))
        .extend(cv.COMPONENT_SCHEMA)
    )


async def to_code(config, radio_var):
    driver = cg.new_Pvariable(config[CONF_DRIVER_ID])
    await cg.register_component(driver, config)
    await spi.register_spi_device(driver, config)

    await cg.add_pin(driver.set_reset_pin, config[CONF_RESET_PIN])
    await cg.add_pin(driver.set_busy_pin, config[CONF_BUSY_PIN])
    await cg.add_pin(driver.set_dio1_pin, config[CONF_DIO1_PIN])
    cg.add(driver.set_tcxo_voltage(config[CONF_TCXO_VOLTAGE]))
    cg.add(driver.set_rf_switch(config[CONF_RF_SWITCH]))
    cg.add(driver.set_use_dcdc(config[CONF_USE_DCDC]))
    cg.add(driver.set_rx_boost(config[CONF_RX_BOOST]))
    cg.add(
        driver.set_payload_length_lambda(
            cg.RawExpression("wmbus_radio::Packet::expected_wire_size")
        )
    )
    cg.add(driver.set_radio(radio_var))
