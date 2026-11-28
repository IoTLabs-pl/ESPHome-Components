#pragma once
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace esphome {
namespace wmbus_meter {

// Guards cumulative counters (energy, volume, heat) against telegrams that decode cleanly but carry
// impossible values: a meter can send a frame that passes the CRC with garbage in its upper digits.
// A counter may not go down, nor grow faster than `max_increase_per_hour` since the last trusted reading.
// Plain logic without ESPHome dependencies; the meter feeds it the values of each decoded telegram.
class CounterCheck {
 public:
  enum class Verdict : uint8_t {
    Accepted,
    Confirmed,   // first trusted reading after boot
    Rebased,     // counters moved away for good, e.g. after a meter swap
    Confirming,  // no trusted reading yet: waiting for telegrams that agree
    Rejected,
  };

  void add_field(const std::string &name) { this->fields_.push_back(name); }
  void set_max_increase_per_hour(double max_increase) { this->max_increase_per_hour_ = max_increase; }
  void set_tolerance(double tolerance) { this->tolerance_ = tolerance; }
  void set_startup_confirmations(uint16_t count) { this->startup_confirmations_ = count; }
  void set_rebase_after(uint16_t count) { this->rebase_after_ = count; }

  const std::vector<std::string> &get_fields() const { return this->fields_; }
  std::optional<double> get_max_increase_per_hour() const { return this->max_increase_per_hour_; }
  double get_tolerance() const { return this->tolerance_; }
  uint16_t get_startup_confirmations() const { return this->startup_confirmations_; }
  uint16_t get_rebase_after() const { return this->rebase_after_; }

  // `values` follow get_fields(); NaN for a field the meter has not sent yet, which is not checked.
  // `now_ms` is a monotonic clock. `why` explains anything but Accepted.
  Verdict check(const std::vector<double> &values, uint64_t now_ms, std::string &why);

 protected:
  struct Reading {
    std::vector<double> values;
    uint64_t at_ms;
  };

  // Whether `values` can follow `prev` after the time that passed; if not, `why` says which field broke it.
  bool follows(const Reading &prev, const std::vector<double> &values, uint64_t now_ms, std::string &why) const;

  std::vector<std::string> fields_;
  std::optional<double> max_increase_per_hour_;
  double tolerance_{0.0};
  uint16_t startup_confirmations_{2};
  uint16_t rebase_after_{0};  // 0: never, only a restart takes a new baseline

  std::optional<Reading> trusted_;
  // Telegrams that agree with each other but not with `trusted_` (or come before it).
  std::optional<Reading> candidate_;
  uint16_t candidate_count_{0};
};

}  // namespace wmbus_meter
}  // namespace esphome
