#include "counter_check.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace esphome {
namespace wmbus_meter {

static std::string describe(const char *format, const std::string &field, double from, double to, double seconds) {
  char buf[160];
  snprintf(buf, sizeof(buf), format, field.c_str(), from, to, seconds);
  return buf;
}

bool CounterCheck::follows(const Reading &prev, const std::vector<double> &values, uint64_t now_ms,
                           std::string &why) const {
  const double seconds = now_ms >= prev.at_ms ? (double) (now_ms - prev.at_ms) / 1000.0 : 0.0;
  for (size_t i = 0; i < this->fields_.size() && i < values.size() && i < prev.values.size(); i++) {
    const double from = prev.values[i];
    const double to = values[i];
    if (std::isnan(from) || std::isnan(to))
      continue;
    // Floating point noise of a value scaled or computed by the driver is not a decrease.
    const double noise = 1e-9 * std::max(1.0, std::fabs(from));
    if (to < from - this->tolerance_ - noise) {
      why = describe("%s went down from %.3f to %.3f (%.0f s apart)", this->fields_[i], from, to, seconds);
      return false;
    }
    if (this->max_increase_per_hour_.has_value() &&
        to - from > *this->max_increase_per_hour_ * seconds / 3600.0 + this->tolerance_) {
      why = describe("%s jumped from %.3f to %.3f in %.0f s", this->fields_[i], from, to, seconds);
      return false;
    }
  }
  return true;
}

CounterCheck::Verdict CounterCheck::check(const std::vector<double> &values, uint64_t now_ms, std::string &why) {
  why.clear();
  if (this->trusted_.has_value()) {
    if (this->follows(*this->trusted_, values, now_ms, why)) {
      this->trusted_ = Reading{values, now_ms};
      this->candidate_.reset();
      this->candidate_count_ = 0;
      return Verdict::Accepted;
    }
    if (this->rebase_after_ == 0)
      return Verdict::Rejected;
  }

  // Nothing trusted yet, or the counters left the trusted reading: count the telegrams that agree in a row.
  std::string ignored;
  if (this->candidate_.has_value() && this->follows(*this->candidate_, values, now_ms, ignored)) {
    this->candidate_count_++;
  } else {
    this->candidate_count_ = 1;
  }
  this->candidate_ = Reading{values, now_ms};

  const bool rebasing = this->trusted_.has_value();
  const uint16_t needed = rebasing ? this->rebase_after_ : this->startup_confirmations_;
  if (this->candidate_count_ < needed) {
    if (!rebasing) {
      char buf[64];
      snprintf(buf, sizeof(buf), "%u of %u matching telegrams", (unsigned) this->candidate_count_, (unsigned) needed);
      why = buf;
      return Verdict::Confirming;
    }
    return Verdict::Rejected;
  }

  char buf[64];
  snprintf(buf, sizeof(buf), "%u matching telegrams in a row", (unsigned) this->candidate_count_);
  why = buf;
  this->trusted_ = this->candidate_;
  this->candidate_.reset();
  this->candidate_count_ = 0;
  return rebasing ? Verdict::Rebased : Verdict::Confirmed;
}

}  // namespace wmbus_meter
}  // namespace esphome
