#include "radio_sx1262.h"

#include <algorithm>
#include <array>
#include <string_view>

#include "component.h"
#include "esphome/core/application.h"
#include "esphome/core/log.h"

namespace esphome::wmbus_radio {

ESPHOME_LOG_TAG(TAG, "SX1262");
static constexpr uint32_t F_XTAL = 32000000;

static constexpr uint8_t byte(uint32_t val, uint8_t n) { return static_cast<uint8_t>(val >> (n * 8)); }

enum class SX1262::Register : uint16_t {
  VERSION_STRING = 0x0320,
  RX_TX_PAYLOAD_LEN = 0x06BB,
  SYNC_WORD_0 = 0x06C0,
  RX_ADDR_POINTER = 0x0803,
  RX_GAIN = 0x08AC,
};

enum class SX1262::Opcode : uint8_t {
  CLEAR_IRQ_STATUS = 0x02,
  CLEAR_DEVICE_ERRORS = 0x07,
  SET_DIO_IRQ_PARAMS = 0x08,
  WRITE_REGISTER = 0x0D,
  GET_PACKET_STATUS = 0x14,
  GET_DEVICE_ERRORS = 0x17,
  READ_REGISTER = 0x1D,
  READ_BUFFER = 0x1E,
  SET_STANDBY = 0x80,
  SET_RX = 0x82,
  SET_RF_FREQUENCY = 0x86,
  CALIBRATE = 0x89,
  SET_PACKET_TYPE = 0x8A,
  SET_MODULATION_PARAMS = 0x8B,
  SET_PACKET_PARAMS = 0x8C,
  SET_BUFFER_BASE_ADDRESS = 0x8F,
  SET_REGULATOR_MODE = 0x96,
  SET_DIO3_AS_TCXO_CTRL = 0x97,
  CALIBRATE_IMAGE = 0x98,
  SET_DIO2_AS_RF_SWITCH_CTRL = 0x9D,
};

void SX1262::setup() {
  this->busy_pin_->setup();
  this->reset_pin_->setup();
  setup_wake_interrupt(this->dio1_pin_, this, gpio::INTERRUPT_RISING_EDGE);
  this->spi_setup();

  if (!this->configure_chip()) {
    this->mark_failed(LOG_STR("Chip configuration failed"));
    return;
  }

  this->restart_rx();
}

void SX1262::reset_chip() {
  this->reset_pin_->digital_write(false);
  delayMicroseconds(100);
  this->reset_pin_->pin_mode(gpio::FLAG_INPUT);
  delay(5);
}

bool SX1262::configure_chip() {
  ESP_LOGV(TAG, "Setting up SX1262");
  this->reset_chip();
  if (!this->wait_for_busy()) {
    ESP_LOGE(TAG, "No response, BUSY stays high after reset");
    return false;
  }

  std::array<uint8_t, 16> version;
  this->read_registers(Register::VERSION_STRING, version);
  if (!std::string_view(reinterpret_cast<const char *>(version.data()), version.size()).starts_with("SX126")) {
    char hex[format_hex_pretty_size(version.size())];
    ESP_LOGE(TAG, "Unexpected version string: %s", format_hex_pretty_to(hex, version));
    return false;
  }

  this->command(Opcode::SET_STANDBY, {0x00});

  if (this->tcxo_voltage_ != TcxoVoltage::NONE) {
    constexpr uint32_t startup_delay_us = 5000;
    constexpr uint32_t startup_delay = startup_delay_us * 1000 / 15625;
    this->command(Opcode::SET_DIO3_AS_TCXO_CTRL, {static_cast<uint8_t>(this->tcxo_voltage_), byte(startup_delay, 2),
                                                  byte(startup_delay, 1), byte(startup_delay, 0)});
  }

  this->command(Opcode::CALIBRATE, {0x7F});
  this->command(Opcode::CALIBRATE_IMAGE, {0xD7, 0xDB});

  std::array<uint8_t, 2> errors;
  this->command(Opcode::GET_DEVICE_ERRORS, {}, errors);
  // Power-up raises XOSC_START_ERR when a TCXO is used.
  const uint16_t device_errors = encode_uint16(errors[0], errors[1]) & ~(1 << 5);
  if (device_errors != 0) {
    ESP_LOGE(TAG, "Calibration failed (device errors 0x%04X), check tcxo_voltage", device_errors);
    return false;
  }
  this->command(Opcode::CLEAR_DEVICE_ERRORS, {0x00, 0x00});

  if (this->rf_switch_) {
    this->command(Opcode::SET_DIO2_AS_RF_SWITCH_CTRL, {0x01});
  }

  this->command(Opcode::SET_REGULATOR_MODE, {this->use_dcdc_});
  this->command(Opcode::SET_PACKET_TYPE, {0x00});

  constexpr uint32_t frequency = 868950000;
  constexpr uint32_t frf = (uint64_t{frequency} << 25) / F_XTAL;
  this->command(Opcode::SET_RF_FREQUENCY, {byte(frf, 3), byte(frf, 2), byte(frf, 1), byte(frf, 0)});

  constexpr uint32_t bitrate = 100000;
  constexpr uint32_t br = 32 * F_XTAL / bitrate;
  constexpr uint32_t freq_dev = 50000;
  constexpr uint32_t fdev = ((uint64_t{freq_dev} << 25) + F_XTAL / 2) / F_XTAL;
  this->command(Opcode::SET_MODULATION_PARAMS,
                {byte(br, 2), byte(br, 1), byte(br, 0), 0x09, 0x0A, byte(fdev, 2), byte(fdev, 1), byte(fdev, 0)});

  this->command(Opcode::SET_PACKET_PARAMS, {0x00, 0x10, 0x04, 0x10, 0x00, 0x00, 0xFF, 0x01, 0x00});
  this->command(Opcode::SET_BUFFER_BASE_ADDRESS, {0x00, 0x00});

  this->write_register(Register::SYNC_WORD_0, {0x54, 0x3D});

  const uint8_t rx_gain = this->rx_boost_ ? 0x96 : 0x94;
  this->write_register(Register::RX_GAIN, {rx_gain});

  this->command(Opcode::SET_DIO_IRQ_PARAMS, {0x00, 0x08, 0x00, 0x08, 0x00, 0x00, 0x00, 0x00});

  ESP_LOGI(TAG, "SX1262 setup done");
  return true;
}

void SX1262::dump_config() {
  ESP_LOGCONFIG(TAG, "Transceiver: SX1262");
  LOG_PIN("  CS Pin: ", this->cs_);
  LOG_PIN("  Reset Pin: ", this->reset_pin_);
  LOG_PIN("  Busy Pin: ", this->busy_pin_);
  LOG_PIN("  DIO1 Pin: ", this->dio1_pin_);
  if (this->tcxo_voltage_ != TcxoVoltage::NONE) {
    ESP_LOGCONFIG(TAG, "  TCXO voltage code: 0x%02X", static_cast<uint8_t>(this->tcxo_voltage_));
  }
  ESP_LOGCONFIG(TAG, "  DIO2 as RF switch: %s", YESNO(this->rf_switch_));
  ESP_LOGCONFIG(TAG, "  Regulator: %s", this->use_dcdc_ ? "DC-DC" : "LDO");
  ESP_LOGCONFIG(TAG, "  RX gain: %s", this->rx_boost_ ? "boosted" : "power saving");
}

void SX1262::restart_rx() {
  this->high_freq_.stop();
  this->received_length_ = 0;
  this->expected_length_ = 0;
  this->rx_active_ = false;
  this->rx_read_offset_ = 0;

  this->command(Opcode::SET_STANDBY, {0x01});
  this->command(Opcode::SET_BUFFER_BASE_ADDRESS, {0x00, 0x00});
  this->write_register(Register::RX_TX_PAYLOAD_LEN, {0xFF});
  this->command(Opcode::CLEAR_IRQ_STATUS, {0xFF, 0xFF});
  this->command(Opcode::SET_RX, {0xFF, 0xFF, 0xFF});
  this->disable_loop();
}

void SX1262::finish_packet() {
  const size_t length = this->expected_length_;
  const float rssi = this->packet_rssi_;
  this->restart_rx();
  this->radio_->feed_packet(std::span<const uint8_t>{this->packet_.data(), length}, rssi);
}

void SX1262::loop() {
  if (!this->rx_active_) {
    if (!this->dio1_pin_->digital_read()) {
      this->disable_loop();
      return;
    }
    this->rx_active_ = true;
    this->last_byte_ms_ = App.get_loop_component_start_time();
    this->packet_rssi_ = this->read_rssi();
    this->high_freq_.start();
  }

  const size_t bytes = this->drain_buffer();
  if (bytes > 0) {
    this->last_byte_ms_ = App.get_loop_component_start_time();
  } else if (App.get_loop_component_start_time() - this->last_byte_ms_ > PACKET_IDLE_TIMEOUT_MS) {
    ESP_LOGW(TAG, "Packet receive timeout, discarding: received=%u expected=%u",
             static_cast<unsigned>(this->received_length_), static_cast<unsigned>(this->expected_length_));
    this->restart_rx();
    return;
  }

  if (this->expected_length_ == 0 && this->payload_length_func_ != nullptr && this->received_length_ > 0) {
    const int32_t expected = this->payload_length_func_(ByteView(this->packet_.data(), this->received_length_));
    if (expected < 0) {
      ESP_LOGVV(TAG, "Packet length lambda discarded packet: received=%u",
                static_cast<unsigned>(this->received_length_));
      this->restart_rx();
      return;
    }
    if (expected > 0) {
      if (static_cast<size_t>(expected) > MAX_PACKET_SIZE) {
        ESP_LOGW(TAG, "Packet length exceeds maximum: length=%" PRId32, expected);
        this->restart_rx();
        return;
      }
      this->expected_length_ = static_cast<uint16_t>(expected);
    }
  }

  if (this->expected_length_ == 0 && this->received_length_ >= MAX_PACKET_SIZE) {
    ESP_LOGW(TAG, "Packet length unresolved after %u bytes, discarding", static_cast<unsigned>(this->received_length_));
    this->restart_rx();
    return;
  }

  if (this->expected_length_ > 0 && this->received_length_ >= this->expected_length_) {
    this->finish_packet();
  }
}

bool SX1262::wait_for_busy() {
  const uint32_t start = millis();
  while (this->busy_pin_->digital_read()) {
    if (millis() - start > 20) {
      ESP_LOGW(TAG, "BUSY wait timeout");
      return false;
    }
  }
  return true;
}

void SX1262::command(Opcode opcode, std::initializer_list<uint8_t> parameters, std::span<uint8_t> response) {
  this->wait_for_busy();
  this->enable();
  this->write_byte(static_cast<uint8_t>(opcode));
  this->write_array(parameters.begin(), parameters.size());
  if (!response.empty()) {
    // Reads return the status byte before the data.
    this->write_byte(0x00);
    this->read_array(response.data(), response.size());
  }
  this->disable();
}

void SX1262::read_registers(Register address, std::span<uint8_t> data) {
  const auto raw = static_cast<uint16_t>(address);
  this->command(Opcode::READ_REGISTER, {byte(raw, 1), byte(raw, 0)}, data);
}

void SX1262::write_register(Register address, std::initializer_list<uint8_t> data) {
  auto raw = static_cast<uint16_t>(address);
  for (const uint8_t value : data) {
    this->command(Opcode::WRITE_REGISTER, {byte(raw, 1), byte(raw, 0), value});
    raw++;
  }
}

uint8_t SX1262::available_bytes() {
  std::array<uint8_t, 1> rx_pointer;
  this->read_registers(Register::RX_ADDR_POINTER, rx_pointer);
  return rx_pointer[0] - this->rx_read_offset_;
}

size_t SX1262::drain_buffer() {
  const size_t limit = this->expected_length_ > 0 ? this->expected_length_ : MAX_PACKET_SIZE;
  const size_t remaining = limit > this->received_length_ ? limit - this->received_length_ : 0;
  const size_t to_read = std::min<size_t>(this->available_bytes(), remaining);
  if (to_read == 0)
    return 0;

  this->command(Opcode::READ_BUFFER, {this->rx_read_offset_},
                std::span(this->packet_).subspan(this->received_length_, to_read));
  this->received_length_ += static_cast<uint16_t>(to_read);
  this->rx_read_offset_ += static_cast<uint8_t>(to_read);
  // The data buffer is a 256-byte ring. Keeping the fixed payload length just behind the read offset lets
  // a frame run past 255 bytes while the chip never overwrites what is still unread.
  this->write_register(Register::RX_TX_PAYLOAD_LEN, {static_cast<uint8_t>(this->rx_read_offset_ - 1)});
  return to_read;
}

float SX1262::read_rssi() {
  std::array<uint8_t, 3> packet_status;
  this->command(Opcode::GET_PACKET_STATUS, {}, packet_status);
  const auto [rx_status, rssi_sync, rssi_average] = packet_status;
  return -static_cast<float>(rssi_sync) / 2.0f;
}

}  // namespace esphome::wmbus_radio
