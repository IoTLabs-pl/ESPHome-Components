#include "transceiver_sx1276.h"

#include "esphome/core/log.h"

namespace esphome {
namespace wmbus_radio {

ESPHOME_LOG_TAG(TAG, "SX1276");

enum class SX1276::Register : uint8_t {
  FIFO = 0x00,
  OP_MODE = 0x01,
  RSSI_VALUE = 0x11,
  IRQ_FLAGS2 = 0x3F,
  VERSION = 0x42,
};

void SX1276::setup() {
  this->reset_pin_->setup();
  this->dio1_pin_->setup();
  this->spi_setup();

  ESP_LOGV(TAG, "Setting up SX1276");
  ESP_LOGVV(TAG, "reset");
  this->reset_pin_->digital_write(0);
  delayMicroseconds(100);
  this->reset_pin_->pin_mode(gpio::FLAG_INPUT);
  delay(5);

  ESP_LOGVV(TAG, "checking silicon revision");
  uint8_t revision = this->read_register(Register::VERSION);
  ESP_LOGVV(TAG, "revision: %02X", revision);
  if (revision < 0x11 || revision > 0x13) {
    ESP_LOGE(TAG, "Invalid silicon revision: %02X", revision);
    this->mark_failed(LOG_STR("Invalid silicon revision"));
    return;
  }

  ESP_LOGVV(TAG, "writing %u configuration registers", static_cast<unsigned>(this->registers_.size()));
  for (const auto &entry : this->registers_)
    this->write_register(entry.address, entry.value);

  ESP_LOGI(TAG, "SX1276 setup done");
}

void SX1276::dump_config() {
  Transceiver::dump_config();
  LOG_PIN("Reset Pin: ", this->reset_pin_);
  LOG_PIN("DIO1 Pin: ", this->dio1_pin_);
}

void SX1276::start_receiver(TaskHandle_t receiver_task) {
  this->data_ready_interrupt_ = {receiver_task, 1};
  this->dio1_pin_->attach_interrupt(&Transceiver::notify_interrupt, &this->data_ready_interrupt_,
                                    gpio::INTERRUPT_FALLING_EDGE);
}

bool SX1276::read(std::span<uint8_t> buffer, TickType_t first_byte_timeout) {
  if (this->dio1_pin_->digital_read() && !ulTaskNotifyTake(pdTRUE, first_byte_timeout))
    return false;

  while (!buffer.empty()) {
    if (this->dio1_pin_->digital_read()) {
      if (!ulTaskNotifyTake(pdTRUE, SINGLE_BYTE_TIMEOUT))
        return false;
    }

    this->enable();
    this->transfer_byte(static_cast<uint8_t>(Register::FIFO));
    while (!buffer.empty() && !this->dio1_pin_->digital_read()) {
      buffer.front() = this->transfer_byte(0x00);
      buffer = buffer.subspan(1);
    }
    this->disable();
  }

  return true;
}

void SX1276::reset_receiver() {
  this->write_register(static_cast<uint8_t>(Register::OP_MODE), 0b001);
  this->write_register(static_cast<uint8_t>(Register::IRQ_FLAGS2), 1 << 4);
  ulTaskNotifyTake(pdTRUE, 0);
  this->write_register(static_cast<uint8_t>(Register::OP_MODE), 0b101);
}

int8_t SX1276::get_rssi() {
  uint8_t rssi = this->read_register(Register::RSSI_VALUE);
  return (int8_t) (-rssi / 2);
}

const char *SX1276::get_name() { return TAG; }

uint8_t SX1276::read_register(Register address) {
  this->enable();
  this->write_byte(static_cast<uint8_t>(address));
  const uint8_t value = this->read_byte();
  this->disable();
  return value;
}

void SX1276::write_register(uint8_t address, uint8_t value) {
  this->enable();
  this->write_byte(address | 0x80);
  this->write_byte(value);
  this->disable();
}

}  // namespace wmbus_radio
}  // namespace esphome
