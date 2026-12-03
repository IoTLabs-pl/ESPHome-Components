import esphome.codegen as cg
from esphome import config_validation as cv
from esphome import pins
from esphome.components import cc1101, spi

CONF_GDO0_PIN = "gdo0_pin"
CONF_DRIVER_ID = "driver_id"

AUTO_LOAD = ("cc1101",)


def config_schema(radio_schema):
    return (
        radio_schema.extend(
            {
                cv.GenerateID(CONF_DRIVER_ID): cv.declare_id(cc1101.CC1101Component),
                cv.Required(CONF_GDO0_PIN): pins.internal_gpio_input_pin_schema,
            }
        )
        .extend(spi.spi_device_schema(cs_pin_required=True))
        .extend(cv.COMPONENT_SCHEMA)
    )


async def to_code(config, radio_var):
    cg.add_define("USE_CC1101_LONG_PACKET")

    driver = cg.new_Pvariable(config[CONF_DRIVER_ID])
    await cg.register_component(driver, config)
    await spi.register_spi_device(driver, config)

    await cg.add_pin(driver.set_gdo0_pin, config[CONF_GDO0_PIN])
    cg.add(driver.set_frequency(868.95e6))
    cg.add(driver.set_modulation_type(cc1101.MODULATION["2-FSK"]))
    cg.add(driver.set_symbol_rate(100000))
    cg.add(driver.set_fsk_deviation(47607))
    cg.add(driver.set_filter_bandwidth(325000))
    cg.add(driver.set_sync_mode(cc1101.SYNC_MODE["16/16"]))
    cg.add(driver.set_sync1(0x54))
    cg.add(driver.set_sync0(0x3D))
    cg.add(driver.set_manchester(False))
    cg.add(driver.set_whitening(False))
    cg.add(driver.set_crc_enable(False))
    cg.add(driver.set_packet_mode(True))

    cg.add(radio_var.attach(cg.TemplateArguments(cc1101.CC1101Listener), driver))
