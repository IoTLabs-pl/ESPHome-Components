import esphome.codegen as cg
from esphome import config_validation as cv
from esphome import pins
from esphome.components import spi, sx127x
from esphome.const import CONF_IRQ_PIN, CONF_RESET_PIN

CONF_DIO1_PIN = "dio1_pin"
CONF_LNA_BOOST = "lna_boost"
CONF_DRIVER_ID = "driver_id"

AUTO_LOAD = ("sx127x",)


def config_schema(radio_schema):
    return cv.All(
        cv.rename_key(
            CONF_IRQ_PIN,
            CONF_DIO1_PIN,
            removed_in="2027.3.0",
            component="wmbus_radio",
        ),
        radio_schema.extend(
            {
                cv.GenerateID(CONF_DRIVER_ID): cv.declare_id(sx127x.SX127x),
                cv.Required(CONF_RESET_PIN): pins.internal_gpio_output_pin_schema,
                cv.Required(CONF_DIO1_PIN): pins.internal_gpio_input_pin_schema,
                cv.Optional(CONF_LNA_BOOST, default=False): cv.boolean,
            }
        )
        .extend(spi.spi_device_schema(cs_pin_required=True))
        .extend(cv.COMPONENT_SCHEMA),
    )


async def to_code(config, radio_var):
    cg.add_define("USE_SX127X_LONG_PACKET")
    cg.add_define("SX127X_LONG_PACKET_BUFFER_SIZE", 440)

    driver = cg.new_Pvariable(config[CONF_DRIVER_ID])
    await cg.register_component(driver, config)
    await spi.register_spi_device(driver, config)

    await cg.add_pin(driver.set_rst_pin, config[CONF_RESET_PIN])
    await cg.add_pin(driver.set_dio1_pin, config[CONF_DIO1_PIN])
    cg.add(driver.set_auto_cal(True))
    cg.add(driver.set_bandwidth(sx127x.BW["125_0kHz"]))
    cg.add(driver.set_afc_bandwidth(sx127x.BW["125_0kHz"]))
    cg.add(driver.set_frequency(868950000))
    cg.add(driver.set_deviation(50000))
    cg.add(driver.set_modulation(sx127x.MOD["FSK"]))
    cg.add(driver.set_bitrate(100000))
    cg.add(driver.set_bitsync(True))
    cg.add(driver.set_packet_mode(True))
    cg.add(driver.set_pa_pin(sx127x.PA_PIN["BOOST"]))
    cg.add(driver.set_pa_ramp(sx127x.RAMP["40us"]))
    cg.add(driver.set_pa_power(17))
    cg.add(driver.set_shaping(sx127x.SHAPING["NONE"]))
    cg.add(driver.set_crc_enable(False))
    cg.add(driver.set_preamble_detect(2))
    cg.add(driver.set_preamble_size(4))
    cg.add(driver.set_preamble_polarity(0x55))
    cg.add(driver.set_preamble_errors(10))
    cg.add(driver.set_coding_rate(sx127x.CODING_RATE["CR_4_5"]))
    cg.add(driver.set_spreading_factor(7))
    cg.add(driver.set_sync_value([0x54, 0x3D]))
    cg.add(driver.set_rx_floor(-94))
    cg.add(driver.set_rx_start(True))

    if config[CONF_LNA_BOOST]:
        cg.add(
            driver.defer(
                cg.RawExpression(
                    f"[{driver}]() {{ if (!{driver}->is_failed()) {driver}->write_register(0x0C | 0x80, 0x23); }}"
                )
            )
        )

    cg.add(radio_var.attach(cg.TemplateArguments(sx127x.SX127xListener), driver))
