from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import esphome.config_validation as cv
from esphome import codegen as cg
from esphome.components import text_sensor

from .. import ReadableEntity, panasonic_aquarea_ns
from ..extractor import (
    LambdaExtractorConfig,
    StringArrayExtractorConfig,
    StringMapExtractorConfig,
)
from ..platform_descriptor import Platform, PlatformDescriptor

TextSensorClass = panasonic_aquarea_ns.class_(
    "TextSensor",
    text_sensor.TextSensor,
    cg.Component,
    ReadableEntity,
)
LabelTextSensorClass = panasonic_aquarea_ns.class_(
    "LabelTextSensor",
    text_sensor.TextSensor,
    cg.Component,
    ReadableEntity,
)


@dataclass(frozen=True)
class TextSensorDescriptor(PlatformDescriptor):
    top: int
    icon: str = cv.UNDEFINED

    ALLOWED_EXTRACTORS: ClassVar = (
        LambdaExtractorConfig.create(cg.std_string),
        StringArrayExtractorConfig,
        StringMapExtractorConfig,
    )

    @property
    def labelled(self) -> bool:
        return not isinstance(self.extractor, LambdaExtractorConfig)

    def create_entity_schema(self) -> cv.Schema:
        return text_sensor.text_sensor_schema(
            LabelTextSensorClass if self.labelled else TextSensorClass,
            icon=self.icon,
            entity_category=self.entity_category,
        )

    async def create_entity(self, config: dict):
        var = await text_sensor.new_text_sensor(config)
        if self.labelled:
            labels = cg.shared_progmem_array(
                "panasonic_aquarea_labels", cg.const_char_ptr, self.extractor.options
            )
            cg.add(var.set_labels(labels))
        return var


# Create platform instance
platform = Platform(Path(__file__).parent, TextSensorDescriptor)
CONFIG_SCHEMA = platform.CONFIG_SCHEMA
to_code = platform.to_code
