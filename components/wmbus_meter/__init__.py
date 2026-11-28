import esphome.codegen as cg
import esphome.config_validation as cv
from esphome import automation
from esphome.components.mqtt import MQTT_PUBLISH_ACTION_SCHEMA
from esphome.components.wmbus_common.drivers.loader import (
    AutoDriver,
    DriverManager,
    FieldKind,
    validate_meter_type,
)
from esphome.components.wmbus_common.drivers.loader.driver import WELL_KNOWN_FIELDS
from esphome.components.wmbus_radio import RadioComponent
from esphome.const import (
    CONF_ID,
    CONF_KEY,
    CONF_PAYLOAD,
    CONF_TYPE,
)
from esphome.core import HexInt

CONF_METER_ID = "meter_id"
CONF_RADIO_ID = "radio_id"
CONF_ON_TELEGRAM = "on_telegram"
CONF_COUNTER_CHECK = "counter_check"
CONF_FIELDS = "fields"
CONF_MAX_INCREASE_PER_HOUR = "max_increase_per_hour"
CONF_TOLERANCE = "tolerance"
CONF_STARTUP_CONFIRMATIONS = "startup_confirmations"
CONF_REBASE_AFTER = "rebase_after"

DOMAIN = "wmbus_meter"

CODEOWNERS = ["@kubasaw"]

DEPENDENCIES = ["wmbus_radio"]
AUTO_LOAD = ["sensor", "text_sensor"]

MULTI_CONF = True


wmbus_meter_ns = cg.esphome_ns.namespace(DOMAIN)
Meter = wmbus_meter_ns.class_("Meter", cg.Component)
MeterPtr = Meter.operator("ptr")
CounterCheck = wmbus_meter_ns.class_("CounterCheck")


def meter_id_validator(meter_id):
    meter_id = cv.string(meter_id).lower().removeprefix("0x")
    meter_id = cv.Length(1, 8)(meter_id)

    try:
        value = int(meter_id, 16)
    except ValueError:
        raise cv.Invalid("Meter ID must be a valid hexadecimal string")
    if value < 0:
        raise cv.Invalid("Meter ID must be a positive hexadecimal integer")

    return HexInt(value)


COUNTER_CHECK_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(CounterCheck),
        cv.Required(CONF_FIELDS): cv.All(
            cv.ensure_list(cv.string_strict), cv.Length(min=1)
        ),
        # In the fields' unit per hour: kWh per hour is kW, m3 per hour is m3/h.
        cv.Optional(CONF_MAX_INCREASE_PER_HOUR): cv.positive_not_null_float,
        cv.Optional(CONF_TOLERANCE, default=0.0): cv.positive_float,
        cv.Optional(CONF_STARTUP_CONFIRMATIONS, default=2): cv.int_range(
            min=1, max=1000
        ),
        cv.Optional(CONF_REBASE_AFTER): cv.int_range(min=2, max=10000),
    }
)

CONFIG_SCHEMA = cv.All(
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(Meter),
            cv.GenerateID(CONF_RADIO_ID): cv.use_id(RadioComponent),
            cv.Required(CONF_METER_ID): meter_id_validator,
            cv.Required(CONF_TYPE): validate_meter_type,
            cv.Optional(CONF_KEY): cv.bind_key(name="Key"),
            cv.Optional(CONF_COUNTER_CHECK): COUNTER_CHECK_SCHEMA,
            cv.Optional(CONF_ON_TELEGRAM): automation.validate_automation({}),
        },
    ).extend(cv.COMPONENT_SCHEMA),
    cv.require_esphome_version(2026, 11, 0),
)


def _request_counter_fields(config):
    # Like a sensor's field: must be numeric in the driver, and gets compiled in.
    if counter_check := config.get(CONF_COUNTER_CHECK):
        for field_name in counter_check[CONF_FIELDS]:
            if field_name in WELL_KNOWN_FIELDS:
                raise cv.Invalid(
                    f"'{field_name}' describes the reception, not a meter counter",
                    [CONF_COUNTER_CHECK, CONF_FIELDS],
                )
            config[CONF_TYPE].request_field(field_name, FieldKind.Numeric)


FINAL_VALIDATE_SCHEMA = _request_counter_fields


async def to_code(config):
    meter = cg.new_Pvariable(config[CONF_ID])
    driver = config[CONF_TYPE]

    # `auto` detects the driver from the first telegram.
    if isinstance(driver, AutoDriver):
        spec = cg.RawExpression("nullptr")
    else:
        index = DriverManager.registry_index(driver)
        spec = cg.RawExpression(f"wmbus::registered_drivers[{index}] /* {driver.name} */")

    key = config.get(CONF_KEY)
    key_bytes = cg.ArrayInitializer(*map(HexInt, bytes.fromhex(key))) if key else None
    cg.add(
        meter.set_driver(spec, config[CONF_METER_ID], cg.ArrayInitializer(key_bytes))
    )

    await cg.add_variable(meter.set_radio, config[CONF_RADIO_ID])
    await cg.register_component(meter, config)

    if counter_check := config.get(CONF_COUNTER_CHECK):
        check = cg.new_Pvariable(counter_check[CONF_ID])
        for field_name in counter_check[CONF_FIELDS]:
            cg.add(check.add_field(field_name))
        if (max_increase := counter_check.get(CONF_MAX_INCREASE_PER_HOUR)) is not None:
            cg.add(check.set_max_increase_per_hour(max_increase))
        cg.add(check.set_tolerance(counter_check[CONF_TOLERANCE]))
        cg.add(
            check.set_startup_confirmations(counter_check[CONF_STARTUP_CONFIRMATIONS])
        )
        if (rebase_after := counter_check.get(CONF_REBASE_AFTER)) is not None:
            cg.add(check.set_rebase_after(rebase_after))
        cg.add(meter.set_counter_check(check))

    for conf in config.get(CONF_ON_TELEGRAM, []):
        await automation.build_parent_callback_automation(
            meter, "on_telegram", (MeterPtr, "meter"), conf
        )


TELEGRAM_MQTT_PUBLISH_ACTION_SCHEMA = cv.All(
    MQTT_PUBLISH_ACTION_SCHEMA.extend(
        {
            cv.Optional(CONF_PAYLOAD): cv.invalid(
                "If you want to specify payload, use generic 'mqtt.publish' action"
            )
        }
    ),
    lambda c: {**c, CONF_PAYLOAD: cv.Lambda("return meter->as_json();")},
)


_MQTT_PUBLISH = automation.ACTION_REGISTRY["mqtt.publish"]

automation.register_action(
    "wmbus_meter.send_telegram_with_mqtt",
    _MQTT_PUBLISH.type_id,
    TELEGRAM_MQTT_PUBLISH_ACTION_SCHEMA,
    synchronous=True,
)(_MQTT_PUBLISH.fun)
