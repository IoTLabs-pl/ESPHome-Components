"""Button platform using generic descriptor."""

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import esphome.config_validation as cv
from esphome import codegen as cg
from esphome.components import button

from .. import WritableEntity, panasonic_aquarea_ns
from ..extractor import BinaryExtractorConfig
from ..platform_descriptor import Platform, PlatformDescriptor

ButtonClass = panasonic_aquarea_ns.class_(
    "Button",
    button.Button,
    cg.Component,
    WritableEntity,
)


@dataclass(frozen=True)
class ButtonDescriptor(PlatformDescriptor):
    """
    Describes a writable button (momentary) entity.
    The corresponding bits are set to `press_value` when pressed.
    """

    set: int | str
    press_value: bool = True

    ALLOWED_EXTRACTORS: ClassVar = (BinaryExtractorConfig,)

    def create_entity_schema(self) -> cv.Schema:
        return button.button_schema(
            class_=ButtonClass,
            entity_category=self.entity_category,
        )

    async def create_entity(self, config: dict):
        var = await button.new_button(config)
        cg.add(var.set_press_value(self.press_value))
        return var


# Create platform instance
platform = Platform(Path(__file__).parent, ButtonDescriptor)
CONFIG_SCHEMA = platform.CONFIG_SCHEMA
to_code = platform.to_code
