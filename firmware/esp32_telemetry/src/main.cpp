/**
 * ESP32 MAVLink WiFi Telemetry Bridge
 * 
 * Nhận dữ liệu UART từ Pixhawk (Serial2) và chuyển tiếp qua WiFi UDP
 * về Laptop để Mission Planner hoặc Python script kết nối.
 * 
 * Đấu dây:
 *   Pixhawk TELEM TX -> ESP32 GPIO16 (RX2)
 *   Pixhawk TELEM RX -> ESP32 GPIO17 (TX2)
 *   Pixhawk 5V       -> ESP32 VIN
 *   Pixhawk GND      -> ESP32 GND
 */

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiUDP.h>

// Cấu hình WiFi Access Point
const char* AP_SSID = WIFI_SSID;
const char* AP_PASS = WIFI_PASS;

// Cấu hình UDP
const int UDP_PORT_LOCAL = UDP_PORT;
WiFiUDP udp;

// Buffer trung chuyển
uint8_t buf[512];

void setup() {
    Serial.begin(115200);           // USB Debug
    Serial2.begin(MAVLINK_BAUD);    // UART kết nối Pixhawk

    // Khởi tạo WiFi Access Point
    WiFi.softAP(AP_SSID, AP_PASS);
    Serial.printf("WiFi AP started: %s\n", AP_SSID);
    Serial.printf("IP: %s\n", WiFi.softAPIP().toString().c_str());

    // Khởi tạo UDP
    udp.begin(UDP_PORT_LOCAL);
    Serial.printf("UDP listening on port %d\n", UDP_PORT_LOCAL);
}

void loop() {
    // UART -> WiFi (Pixhawk gửi telemetry ra Laptop)
    int available = Serial2.available();
    if (available > 0) {
        int len = Serial2.readBytes(buf, min(available, (int)sizeof(buf)));
        udp.beginPacket(WiFi.softAPIP(), UDP_PORT_LOCAL);
        udp.write(buf, len);
        udp.endPacket();
    }

    // WiFi -> UART (Laptop gửi lệnh xuống Pixhawk)
    int packetSize = udp.parsePacket();
    if (packetSize > 0) {
        int len = udp.read(buf, sizeof(buf));
        Serial2.write(buf, len);
    }
}
