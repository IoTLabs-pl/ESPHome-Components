#pragma once

#include "transceiver.h"

namespace esphome {
namespace wmbus_radio {

class SX1276 final : public Transceiver {
 public:
  void setup() override;
  void dump_config() override;
  void start_receiver(TaskHandle_t receiver_task) override;
  void reset_receiver() override;
  bool read(std::span<uint8_t> buffer, TickType_t first_byte_timeout) override;
  int8_t get_rssi() override;
  const char *get_name() override;

  void set_reset_pin(InternalGPIOPin *reset_pin) { this->reset_pin_ = reset_pin; }
  void set_dio1_pin(InternalGPIOPin *dio1_pin) { this->dio1_pin_ = dio1_pin; }
  void set_registers(const RegisterValue *registers, size_t size) { this->registers_ = {registers, size}; }
  void write_register(uint8_t address, uint8_t value);

 private:
  enum class Register : uint8_t;
  InternalGPIOPin *reset_pin_;
  InternalGPIOPin *dio1_pin_;
  InterruptContext data_ready_interrupt_;
  std::span<const RegisterValue> registers_;

  uint8_t read_register(Register address);
};

}  // namespace wmbus_radio
}  // namespace esphome
