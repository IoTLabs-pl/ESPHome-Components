#pragma once

#include "transceiver.h"

namespace esphome {
namespace wmbus_radio {

using SX1262SetupByte = uint8_t;

class SX1262 final : public Transceiver {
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
  void set_busy_pin(InternalGPIOPin *busy_pin) { this->busy_pin_ = busy_pin; }
  void set_tcxo_voltage(uint8_t tcxo_voltage) { this->tcxo_voltage_ = tcxo_voltage; }
  void set_rf_switch(bool rf_switch) { this->rf_switch_ = rf_switch; }
  void set_use_dcdc(bool use_dcdc) { this->use_dcdc_ = use_dcdc; }
  void set_rx_boost(bool rx_boost) { this->rx_boost_ = rx_boost; }
  void set_setup_commands(const uint8_t *commands, size_t size, size_t before_size) {
    this->before_calibration_ = {commands, before_size};
    this->after_calibration_ = {commands + before_size, size - before_size};
  }
  void write_register(uint16_t address, uint8_t value);

 private:
  enum class Register : uint16_t;
  enum class Opcode : uint8_t;
  enum class Interrupt : uint32_t {
    SYNC_WORD = 1 << 0,
    BUSY_READY = 1 << 1,
  };

  InternalGPIOPin *reset_pin_;
  InternalGPIOPin *dio1_pin_;
  InternalGPIOPin *busy_pin_;
  uint8_t tcxo_voltage_;
  bool rf_switch_;
  bool use_dcdc_;
  bool rx_boost_;
  uint8_t rx_read_offset_{0};
  InterruptContext sync_word_interrupt_;
  InterruptContext busy_ready_interrupt_;
  std::span<const uint8_t> before_calibration_;
  std::span<const uint8_t> after_calibration_;

  bool configure_chip();
  bool wait_for_busy();
  bool wait_for(Interrupt interrupt, TickType_t timeout);
  void execute_setup_commands(std::span<const uint8_t> commands);

  void command(Opcode opcode, std::initializer_list<uint8_t> parameters, std::span<uint8_t> response = {});
  void command(Opcode opcode, std::span<const uint8_t> parameters, std::span<uint8_t> response = {});
  void read_registers(Register address, std::span<uint8_t> data);
  void write_register(Register address, std::initializer_list<uint8_t> data);

  uint8_t available_bytes();
  size_t read_buffer(std::span<uint8_t> target);
};

}  // namespace wmbus_radio
}  // namespace esphome
