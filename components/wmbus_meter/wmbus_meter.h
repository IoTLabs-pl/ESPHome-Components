#pragma once
#include <array>
#include <optional>
#include <string>

#include "esphome/core/component.h"
#include "esphome/core/helpers.h"

#include "esphome/components/wmbus_radio/component.h"
#include "esphome/components/wmbus_common/meter.h"

namespace esphome {
namespace wmbus_meter {
class Meter : public Component {
 public:
  // A null spec is `type: auto`: the driver is detected from the first telegram.
  void set_driver(const wmbus::DriverSpec *spec, uint32_t id, std::optional<std::array<uint8_t, 16>> key);
  void set_radio(wmbus_radio::Radio *radio);

  void dump_config() override;

  template<typename F> void on_telegram(F &&callback) {
    this->on_telegram_callback_manager_.add(std::forward<F>(callback));
  }

  std::string id() const;
  [[deprecated("Use id()")]] std::string get_id() const { return this->id(); }

  std::string as_json() const;
  optional<std::string> string_field(const std::string &field_name) const;
  [[deprecated("Use string_field()")]] optional<std::string> get_string_field(const std::string &field_name) const {
    return this->string_field(field_name);
  }
  optional<float> numeric_field(const std::string &field_name) const;
  [[deprecated("Use numeric_field()")]] optional<float> get_numeric_field(const std::string &field_name) const {
    return this->numeric_field(field_name);
  }

 protected:
  wmbus::MeterState state_;

  CallbackManager<void()> on_telegram_callback_manager_;

  void handle_frame(wmbus_radio::Frame *frame);
};
}  // namespace wmbus_meter
}  // namespace esphome
