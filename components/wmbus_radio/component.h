#pragma once

#include <cstdint>
#include <span>
#include <vector>

#include "esphome/core/component.h"

#include "packet.h"

namespace esphome {
namespace wmbus_radio {

class Radio : public Component {
 public:
  void feed_packet(std::span<const uint8_t> raw, float rssi);
  void feed_frame(Frame &frame);

  template<typename Listener, typename Driver> void attach(Driver *driver) {
    if constexpr (requires { driver->set_payload_length_lambda(nullptr); }) {
      struct Adapter final : Listener {
        Radio *radio;
        explicit Adapter(Radio *radio) : radio(radio) {}
        void on_packet(std::span<const uint8_t> packet, float rssi, float) override {
          this->radio->feed_packet(packet, rssi);
        }
      };
      driver->set_payload_length_lambda([](ByteView data) { return Packet::expected_wire_size(data); });
      driver->register_listener(new Adapter(this));
    } else {
      struct Adapter final : Listener {
        Radio *radio;
        explicit Adapter(Radio *radio) : radio(radio) {}
        void on_packet(const std::vector<uint8_t> &packet, float, float rssi, uint8_t) override {
          this->radio->feed_packet(packet, rssi);
        }
      };
      driver->set_packet_length_lambda(
          [](const std::vector<uint8_t> &data) { return Packet::expected_wire_size(data); });
      driver->register_listener(new Adapter(this));
    }
  }

  template<typename F> void on_frame(F &&callback) { this->on_frame_callback_manager_.add(std::forward<F>(callback)); }
  template<typename F> void on_packet(F &&callback) {
    this->on_packet_callback_manager_.add(std::forward<F>(callback));
  }

 protected:
  CallbackManager<void(Frame *)> on_frame_callback_manager_;
  LazyCallbackManager<void(Packet *)> on_packet_callback_manager_;
};

}  // namespace wmbus_radio
}  // namespace esphome
