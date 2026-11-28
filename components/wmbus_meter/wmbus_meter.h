#pragma once
#include <array>
#include <optional>
#include <string>
#include <vector>

#include "esphome/core/component.h"
#include "esphome/core/helpers.h"

#include "esphome/components/wmbus_radio/component.h"
#include "esphome/components/wmbus_common/meter.h"

#include "counter_check.h"

namespace esphome {
namespace wmbus_meter {
class Meter : public Component {
 public:
  // A null spec is `type: auto`: the driver is detected from the first telegram.
  void set_driver(const wmbus::DriverSpec *spec, uint32_t id, std::optional<std::array<uint8_t, 16>> key);
  void set_radio(wmbus_radio::Radio *radio);
  void set_counter_check(CounterCheck *counter_check) { this->counter_check_ = counter_check; }

  void dump_config() override;

  template<typename F> void on_telegram(F &&callback) {
    this->on_telegram_callback_manager_.add(std::forward<F>(callback));
  }

  std::string get_id() const;

  std::string as_json();
  optional<std::string> get_string_field(const std::string &field_name);
  optional<float> get_numeric_field(const std::string &field_name);

 protected:
  wmbus::MeterState state_;

  CallbackManager<void()> on_telegram_callback_manager_;

  // What a telegram changes in state_, kept from the last one counter_check_ let through.
  struct Snapshot {
    std::vector<wmbus::Value> values;
    int rssi_dbm;
    std::optional<time_t> timestamp;
    wmbus::Status decoding_errors;
  };
  CounterCheck *counter_check_{nullptr};
  std::optional<Snapshot> last_passed_;

  void handle_frame(wmbus_radio::Frame *frame);
  // False when the counter check turns the telegram down; state_ is then rolled back.
  bool passes_counter_check_();
  void roll_back_();
};
}  // namespace wmbus_meter
}  // namespace esphome
