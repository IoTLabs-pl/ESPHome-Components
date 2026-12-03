#pragma once

#include <array>
#include <cstdint>
#include <initializer_list>
#include <span>

#include "esphome/components/spi/spi.h"
#include "esphome/core/component.h"
#include "esphome/core/gpio.h"
#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"

namespace esphome::wmbus_radio {

class Radio;

using payload_length_func_t = int32_t (*)(std::span<const uint8_t>);

class SX1262 final : public Component,
                     public spi::SPIDevice<spi::BIT_ORDER_MSB_FIRST, spi::CLOCK_POLARITY_LOW, spi::CLOCK_PHASE_LEADING,
                                           spi::DATA_RATE_8MHZ> {
 public:
  enum class TcxoVoltage : uint8_t {
    V1_6 = 0x00,
    V1_7 = 0x01,
    V1_8 = 0x02,
    V2_2 = 0x03,
    V2_4 = 0x04,
    V2_7 = 0x05,
    V3_0 = 0x06,
    V3_3 = 0x07,
    NONE = 0xFF,
  };

  float get_setup_priority() const override { return setup_priority::PROCESSOR; }
  void setup() override;
  void loop() override;
  void dump_config() override;

  void set_radio(Radio *radio) { this->radio_ = radio; }
  void set_reset_pin(InternalGPIOPin *reset_pin) { this->reset_pin_ = reset_pin; }
  void set_busy_pin(InternalGPIOPin *busy_pin) { this->busy_pin_ = busy_pin; }
  void set_dio1_pin(InternalGPIOPin *dio1_pin) { this->dio1_pin_ = dio1_pin; }
  void set_tcxo_voltage(TcxoVoltage tcxo_voltage) { this->tcxo_voltage_ = tcxo_voltage; }
  void set_rf_switch(bool rf_switch) { this->rf_switch_ = rf_switch; }
  void set_use_dcdc(bool use_dcdc) { this->use_dcdc_ = use_dcdc; }
  void set_rx_boost(bool rx_boost) { this->rx_boost_ = rx_boost; }
  void set_payload_length_lambda(payload_length_func_t func) { this->payload_length_func_ = func; }

 private:
  enum class Register : uint16_t;
  enum class Opcode : uint8_t;

  static constexpr size_t MAX_PACKET_SIZE = 440;
  static constexpr uint32_t PACKET_IDLE_TIMEOUT_MS = 15;

  Radio *radio_{nullptr};
  InternalGPIOPin *reset_pin_{nullptr};
  InternalGPIOPin *busy_pin_{nullptr};
  InternalGPIOPin *dio1_pin_{nullptr};
  TcxoVoltage tcxo_voltage_{TcxoVoltage::NONE};
  bool rf_switch_{false};
  bool use_dcdc_{true};
  bool rx_boost_{false};
  payload_length_func_t payload_length_func_{nullptr};

  std::array<uint8_t, MAX_PACKET_SIZE> packet_;
  uint16_t received_length_{0};
  uint16_t expected_length_{0};
  uint32_t last_byte_ms_{0};
  float packet_rssi_{0.0f};
  uint8_t rx_read_offset_{0};
  bool rx_active_{false};
  HighFrequencyLoopRequester high_freq_;

  bool configure_chip();
  void reset_chip();
  bool wait_for_busy();
  void restart_rx();
  void finish_packet();

  void command(Opcode opcode, std::initializer_list<uint8_t> parameters, std::span<uint8_t> response = {});
  void read_registers(Register address, std::span<uint8_t> data);
  void write_register(Register address, std::initializer_list<uint8_t> data);

  uint8_t available_bytes();
  size_t drain_buffer();
  float read_rssi();
};

}  // namespace esphome::wmbus_radio
