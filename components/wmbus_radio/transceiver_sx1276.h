#pragma once

#include "transceiver.h"

namespace esphome {
namespace wmbus_radio {

class SX1276 final : public SPITransceiver<spi::DATA_RATE_8MHZ> {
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
  void set_lna_boost(bool lna_boost) { this->lna_boost_ = lna_boost; }
  void set_frequency(uint32_t frequency) { this->frequency_ = frequency; }
  void set_bandwidth(uint32_t bandwidth) { this->bandwidth_ = bandwidth; }
  void set_bitrate(uint32_t bitrate) { this->bitrate_ = bitrate; }
  void set_deviation(uint32_t deviation) { this->deviation_ = deviation; }

 private:
  enum class Register : uint8_t;
  InternalGPIOPin *reset_pin_;
  InternalGPIOPin *dio1_pin_;
  bool lna_boost_;
  uint32_t frequency_;
  uint32_t bandwidth_;
  uint32_t bitrate_;
  uint32_t deviation_;
  InterruptContext data_ready_interrupt_;

  uint8_t read_register(Register address);
  void write_register(Register address, std::initializer_list<uint8_t> data);
};

}  // namespace wmbus_radio
}  // namespace esphome
