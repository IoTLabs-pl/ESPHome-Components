#pragma once

#include "transceiver.h"

namespace esphome {
namespace wmbus_radio {

class CC1101 final : public Transceiver {
 public:
  enum class Register : uint8_t {
    VERSION = 0x31,
    RSSI = 0x34,
    RXBYTES = 0x3B,
    FIFO = 0x3F,
  };

  void setup() override;
  void dump_config() override;
  void start_receiver(TaskHandle_t receiver_task) override;
  void reset_receiver() override;
  bool read(std::span<uint8_t> buffer, TickType_t first_byte_timeout) override;
  int8_t get_rssi() override;
  const char *get_name() override;

  void set_gdo_pin(InternalGPIOPin *gdo_pin, bool gdo0) {
    this->gdo_pin_ = gdo_pin;
    this->gdo0_ = gdo0;
  }
  void set_registers(const RegisterValue *registers, size_t size) { this->registers_ = {registers, size}; }
  void write_register(uint8_t address, uint8_t value);

 private:
  enum class Strobe : uint8_t;
  InternalGPIOPin *gdo_pin_;
  bool gdo0_;
  InterruptContext sync_word_interrupt_;
  std::span<const RegisterValue> registers_;

  void strobe(Strobe command);
  uint8_t read_register(Register address);
  uint8_t read_stable_register(Register address);
  uint8_t available_bytes();
  size_t read_fifo(std::span<uint8_t> target);
};

}  // namespace wmbus_radio
}  // namespace esphome
