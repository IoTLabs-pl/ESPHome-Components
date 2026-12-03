import esphome.config_validation as cv
from esphome.components import spi
from esphome.core import CORE
from esphome.loader import get_component

from . import radio_cc1101, radio_sx1262, radio_sx1276
from .radio import DOMAIN, RadioComponent, register_radio
from .radio import SCHEMA as RADIO_SCHEMA

__all__ = ["RadioComponent"]

CODEOWNERS = ["@kubasaw"]
DEPENDENCIES = ["spi"]
MULTI_CONF = True

CONF_RADIO_TYPE = "radio_type"

RADIOS = {
    "SX1276": radio_sx1276,
    "CC1101": radio_cc1101,
    "SX1262": radio_sx1262,
}


def AUTO_LOAD(config):
    deps = {
        dep
        for c in config
        for dep in getattr(RADIOS[c[CONF_RADIO_TYPE]], "AUTO_LOAD", ())
    }
    for dep in deps:
        get_component(dep).module.MULTI_CONF_NO_DEFAULT = True
    return ["wmbus_common", *deps]


CONFIG_SCHEMA = cv.All(
    cv.typed_schema(
        {name: module.config_schema(RADIO_SCHEMA) for name, module in RADIOS.items()},
        key=CONF_RADIO_TYPE,
        upper=True,
    ),
    cv.require_esphome_version(2026, 12, 0),
)

FINAL_VALIDATE_SCHEMA = spi.final_validate_device_schema(
    DOMAIN, require_mosi=True, require_miso=True
)


def FILTER_SOURCE_FILES():
    used = {config[CONF_RADIO_TYPE] for config in CORE.config[DOMAIN]}
    return [
        filename
        for name, module in RADIOS.items()
        if name not in used
        for filename in getattr(module, "SOURCE_FILES", ())
    ]


async def to_code(config):
    radio_var = await register_radio(config)
    await RADIOS[config[CONF_RADIO_TYPE]].to_code(config, radio_var)
