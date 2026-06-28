/**
 * STM32 Custom Sensor Node
 * 
 * Placeholder - chờ đội phần cứng chốt phương án cảm biến.
 * Khi có cảm biến cụ thể, sẽ bổ sung:
 *   - Đọc dữ liệu I2C/SPI từ cảm biến
 *   - Đóng gói theo chuẩn UAVCAN/DroneCAN
 *   - Gửi về Flight Controller qua CAN bus
 */

#include <Arduino.h>

void setup() {
    Serial.begin(115200);
    Serial.println("STM32 Sensor Node - Waiting for hardware config...");
}

void loop() {
    // TODO: Đọc cảm biến và gửi qua CAN bus
    delay(1000);
}
