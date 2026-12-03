#include "component.h"

#include <cmath>

#include "esphome/core/log.h"

namespace esphome {
namespace wmbus_radio {
ESPHOME_LOG_TAG(TAG, "wmbus");

void Radio::feed_packet(std::span<const uint8_t> raw, float rssi) {
  Packet packet(raw, static_cast<int8_t>(std::lround(rssi)));
  this->on_packet_callback_manager_(&packet);

  auto frame = packet.convert_to_frame();
  if (!frame)
    return;

  this->feed_frame(*frame);
}

void Radio::feed_frame(Frame &frame) {
  ESP_LOGI(TAG, "Frame created (%zu bytes) [RSSI: %d, mode:%s%s]", frame.data().size(), frame.rssi(),
           toString(frame.link_mode()), toString(frame.block_type()));

  this->on_frame_callback_manager_(&frame);

  ESP_LOGI(TAG, "Telegram handled by %d handlers", frame.frame_handlers_count());
}

}  // namespace wmbus_radio
}  // namespace esphome
