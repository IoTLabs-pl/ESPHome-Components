#include "wmbus_meter.h"
#include "esphome/core/alloc_helpers.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"

#include <cmath>

namespace esphome {
namespace wmbus_meter {
ESPHOME_LOG_TAG(TAG, "wmbus_meter");

void Meter::set_driver(const wmbus::DriverSpec *spec, uint32_t id, std::optional<std::array<uint8_t, 16>> key) {
  this->state_ = wmbus::MeterState(spec, id, std::move(key));
}

std::string Meter::get_id() const { return str_sprintf("%08x", (unsigned) this->state_.id); }

void Meter::set_radio(wmbus_radio::Radio *radio) {
  radio->on_frame([this](wmbus_radio::Frame *frame) { return this->handle_frame(frame); });
}

void Meter::dump_config() {
  ESP_LOGCONFIG(TAG, "wM-Bus Meter:");
  ESP_LOGCONFIG(TAG, "  ID: %08x", (unsigned) this->state_.id);
  ESP_LOGCONFIG(TAG, "  Driver: %s", this->state_.spec == nullptr ? "auto" : this->state_.spec->name);
  ESP_LOGCONFIG(TAG, "  Key: %s", this->state_.key ? "***" : "not-encrypted");
  if (this->counter_check_ != nullptr) {
    const CounterCheck &check = *this->counter_check_;
    ESP_LOGCONFIG(TAG, "  Counter check:");
    for (const std::string &field : check.get_fields())
      ESP_LOGCONFIG(TAG, "    Field: %s", field.c_str());
    if (check.get_max_increase_per_hour().has_value())
      ESP_LOGCONFIG(TAG, "    Max increase per hour: %g", *check.get_max_increase_per_hour());
    ESP_LOGCONFIG(TAG, "    Tolerance: %g", check.get_tolerance());
    ESP_LOGCONFIG(TAG, "    Startup confirmations: %u", (unsigned) check.get_startup_confirmations());
    if (check.get_rebase_after() > 0)
      ESP_LOGCONFIG(TAG, "    Rebase after: %u", (unsigned) check.get_rebase_after());
  }
}

void Meter::handle_frame(wmbus_radio::Frame *frame) {
  switch (this->state_.handle_telegram(frame->data(), frame->rssi())) {
    case wmbus::Result::NotForThisMeter:
      return;

    case wmbus::Result::NotDecoded:
      // Ours but unreadable: sensors are not refreshed with stale values.
      frame->mark_as_handled();
      ESP_LOGW(TAG, "Telegram from %08x could not be decoded: %s %s", (unsigned) this->state_.id,
               this->state_.last_error.name(), this->state_.last_error.detail.c_str());
      return;

    case wmbus::Result::Ok:
      frame->mark_as_handled();
      if (this->counter_check_ != nullptr && !this->passes_counter_check_())
        return;
      this->defer([this]() { this->on_telegram_callback_manager_(); });
      return;
  }
}

bool Meter::passes_counter_check_() {
  std::vector<double> values;
  for (const std::string &field : this->counter_check_->get_fields()) {
    const wmbus::Value value = this->state_.value(field);
    const double *number = std::get_if<double>(&value);
    values.push_back(number != nullptr ? *number : wmbus::NOT_A_NUMBER);
  }

  std::string why;
  switch (this->counter_check_->check(values, millis_64(), why)) {
    case CounterCheck::Verdict::Accepted:
      break;
    case CounterCheck::Verdict::Confirmed:
      ESP_LOGI(TAG, "Counters of %08x confirmed: %s", (unsigned) this->state_.id, why.c_str());
      break;
    case CounterCheck::Verdict::Rebased:
      ESP_LOGW(TAG, "Counters of %08x taken as the new baseline: %s", (unsigned) this->state_.id, why.c_str());
      break;
    case CounterCheck::Verdict::Confirming:
      ESP_LOGI(TAG, "Telegram from %08x held back until the counters are confirmed: %s", (unsigned) this->state_.id,
               why.c_str());
      this->roll_back_();
      return false;
    case CounterCheck::Verdict::Rejected:
      ESP_LOGW(TAG, "Telegram from %08x rejected: %s", (unsigned) this->state_.id, why.c_str());
      this->roll_back_();
      return false;
  }

  this->last_passed_ =
      Snapshot{this->state_.values, this->state_.rssi_dbm, this->state_.timestamp, this->state_.decoding_errors};
  return true;
}

void Meter::roll_back_() {
  // Sensors, lambdas and as_json() keep seeing the last telegram that passed.
  if (this->last_passed_.has_value()) {
    this->state_.values = this->last_passed_->values;
    this->state_.rssi_dbm = this->last_passed_->rssi_dbm;
    this->state_.timestamp = this->last_passed_->timestamp;
    this->state_.decoding_errors = this->last_passed_->decoding_errors;
    return;
  }
  for (wmbus::Value &value : this->state_.values)
    value = wmbus::Value{};
  this->state_.timestamp.reset();
}

std::string Meter::as_json() {
  if (!this->state_.timestamp)
    return "{}";
  return this->state_.to_json();
}

optional<std::string> Meter::get_string_field(const std::string &field_name) {
  if (!this->state_.timestamp)
    return {};
  if (field_name == "media")
    return std::string(this->state_.media_type);
  if (field_name == "timestamp")
    return wmbus::format_time((double) *this->state_.timestamp, wmbus::TimeFormat::TimestampUTC);

  const wmbus::Value value = this->state_.value(field_name);
  if (const double *number = std::get_if<double>(&value)) {
    const wmbus::FieldSpec *f = this->state_.find_field(field_name);
    if (f && f->json_date && !std::isnan(*number))
      return wmbus::format_time(*number, *f->json_date);
  }
  if (!std::holds_alternative<std::string>(value))
    return {};
  return std::get<std::string>(value);
}

optional<float> Meter::get_numeric_field(const std::string &field_name) {
  if (!this->state_.timestamp)
    return {};

  // RSSI and timestamp describe the reception, not the meter, so neither is a field.
  if (field_name == "rssi_dbm")
    return this->state_.rssi_dbm;
  if (field_name == "timestamp")
    return *this->state_.timestamp;

  const wmbus::Value value = this->state_.value(field_name);
  if (!std::holds_alternative<double>(value))
    return {};
  const double number = std::get<double>(value);
  return std::isnan(number) ? optional<float>{} : optional<float>((float) number);
}

}  // namespace wmbus_meter
}  // namespace esphome
