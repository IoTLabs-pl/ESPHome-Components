"""Regression tests for the generated radio profiles."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "components"))

from wmbus_radio.transceiver_cc1101 import Register as CC1101Register  # noqa: E402
from wmbus_radio.transceiver_cc1101 import registers as cc1101_registers  # noqa: E402
from wmbus_radio.transceiver_sx1262 import Opcode as SX1262Opcode  # noqa: E402
from wmbus_radio.transceiver_sx1262 import Register as SX1262Register  # noqa: E402
from wmbus_radio.transceiver_sx1262 import setup_commands  # noqa: E402
from wmbus_radio.transceiver_sx1276 import Register as SX1276Register  # noqa: E402
from wmbus_radio.transceiver_sx1276 import registers as sx1276_registers  # noqa: E402


def test_cc1101_default_profile():
    values = dict(
        cc1101_registers(
            {
                "frequency": 868_950_000,
                "bandwidth": 232_143,
                "bitrate": 100_000,
                "deviation": 50_800,
                "gdo2_pin": object(),
            }
        )
    )

    assert values[CC1101Register.FREQ2] == 0x21
    assert values[CC1101Register.FREQ2 + 1] == 0x6B
    assert values[CC1101Register.FREQ2 + 2] == 0xD0
    assert values[CC1101Register.MDMCFG4] == 0x7B
    assert values[CC1101Register.MDMCFG4 + 1] == 0xF8
    assert values[CC1101Register.MDMCFG4 + 2] == 0x06
    assert values[CC1101Register.DEVIATN] == 0x50


def test_sx1276_default_profile():
    values = dict(
        sx1276_registers(
            {
                "frequency": 868_950_000,
                "bandwidth": 125_000,
                "bitrate": 100_000,
                "deviation": 50_000,
                "lna_boost": False,
            }
        )
    )

    assert values[SX1276Register.FRF_MSB] == 0xD9
    assert values[SX1276Register.FRF_MSB + 1] == 0x3C
    assert values[SX1276Register.FRF_MSB + 2] == 0xCC
    assert values[SX1276Register.RX_BW] == 0x02
    assert values[SX1276Register.FDEV_MSB] == 0x03
    assert values[SX1276Register.FDEV_MSB + 1] == 0x33
    assert values[SX1276Register.BITRATE_MSB] == 0x01
    assert values[SX1276Register.BITRATE_MSB + 1] == 0x40
    assert values[SX1276Register.BITRATE_FRAC] == 0x00


def test_sx1262_default_profile():
    before, after = setup_commands(
        {
            "frequency": 868_950_000,
            "bandwidth": 234_300,
            "bitrate": 100_000,
            "deviation": 50_000,
            "tcxo_voltage": 2,
            "rf_switch": True,
            "use_dcdc": True,
            "rx_boost": False,
        }
    )

    assert before == [
        (SX1262Opcode.SET_STANDBY, [0x00]),
        (SX1262Opcode.SET_DIO3_AS_TCXO_CTRL, [0x02, 0x00, 0x01, 0x40]),
        (SX1262Opcode.CALIBRATE, [0x7F]),
        (SX1262Opcode.CALIBRATE_IMAGE, [0xD7, 0xDB]),
    ]
    assert after[0:5] == [
        (SX1262Opcode.SET_DIO2_AS_RF_SWITCH_CTRL, [0x01]),
        (SX1262Opcode.SET_REGULATOR_MODE, [0x01]),
        (SX1262Opcode.SET_PACKET_TYPE, [0x00]),
        (
            SX1262Opcode.SET_RF_FREQUENCY,
            [0x36, 0x4F, 0x33, 0x33],
        ),
        (
            SX1262Opcode.SET_MODULATION_PARAMS,
            [0x00, 0x28, 0x00, 0x09, 0x0A, 0x00, 0xCC, 0xCD],
        ),
    ]
    assert after[7:11] == [
        (
            SX1262Opcode.WRITE_REGISTER,
            [0x06, 0xC0, 0x54],
        ),
        (
            SX1262Opcode.WRITE_REGISTER,
            [0x06, 0xC1, 0x3D],
        ),
        (
            SX1262Opcode.WRITE_REGISTER,
            [SX1262Register.RX_GAIN >> 8, SX1262Register.RX_GAIN & 0xFF, 0x94],
        ),
        (
            SX1262Opcode.SET_DIO_IRQ_PARAMS,
            [0x00, 0x08, 0x00, 0x08, 0x00, 0x00, 0x00, 0x00],
        ),
    ]
