# Task 4: Nghiên cứu giao thức truyền thông nội bộ (DroneCAN / UAVCAN)

## 4.1 Tổng quan DroneCAN (trước đây là UAVCAN v0)

**DroneCAN** là giao thức mạng nội bộ (in-vehicle network) thiết kế chuyên biệt cho hệ thống hàng không không người lái (UAV) và robot, hoạt động dựa trên bus vật lý **CAN** (Controller Area Network).

- **Kiến trúc**: Publisher/Subscriber và Request/Response.
- **Tại sao dùng CAN thay vì UART/I2C/SPI?**
  - **Kháng nhiễu tốt**: CAN dùng tín hiệu vi sai (CAN-H, CAN-L), rất bền bỉ trong môi trường nhiều nhiễu từ động cơ (EMI).
  - **Topology**: Bus topology, cho phép kết nối hàng chục thiết bị trên cùng 2 dây tín hiệu (Daisy chain hoặc Hub), thay vì nối điểm-điểm (point-to-point) như UART.
  - **Tự động phân xử**: Xử lý xung đột truyền tin bằng ID ưu tiên.

## 4.2 Lớp vật lý (Physical Layer) với STM32

STM32 (được dùng làm mạch điều khiển bay FC hoặc mạch phụ trợ Peripheral) thường được tích hợp sẵn khối xử lý CAN/FDCAN (như STM32F4, STM32H7, STM32F103).

Tuy nhiên, STM32 chỉ xuất tín hiệu CAN_TX và CAN_RX (TTL level). Cần một chip **CAN Transceiver** (ví dụ: TJA1050, MCP2551, SN65HVD230) để chuyển đổi TTL sang tín hiệu vi sai CAN-H/CAN-L.

```
[ STM32 MCU ]              [ CAN Transceiver ]           [ CAN BUS ]
  CAN_TX ────────────────> TXD             CANH ═════════> Đến các Node khác
  CAN_RX <──────────────── RXD             CANL ═════════> Đến các Node khác
```

## 4.3 Cấu trúc bản tin DroneCAN (Message Structure)

Mỗi thông điệp DroneCAN gồm có:

1. **CAN ID (29-bit Extended Format)**:
   - Priority (5 bit): Mức độ ưu tiên của tin nhắn.
   - Message Type ID (16 bit): Định danh loại dữ liệu (VD: GPS, Compass, Battery).
   - Source Node ID (7 bit): Định danh thiết bị gửi (1-127).

2. **Payload (Tối đa 8 bytes đối với CAN 2.0B)**:
   - Dữ liệu thực tế. Nếu dữ liệu lớn hơn 8 bytes, DroneCAN tự động phân mảnh (multi-frame transfer) bằng cách thêm 1 byte Tail Byte.

## 4.4 Các loại Node (Thiết bị) phổ biến trên DroneCAN

Trong đồ án của bạn, việc kết nối các ngoại vi qua DroneCAN mang lại lợi ích lớn:
- **Node GPS/Compass (Here3, Matek M9N-CAN)**: Truyền cả dữ liệu GPS và La bàn qua CAN, không cần cắm thêm cổng I2C dễ nhiễu.
- **Node ESC (DroneCAN ESC)**: Gửi lệnh điều khiển động cơ và nhận phản hồi (vòng tua, dòng điện, nhiệt độ) theo thời gian thực.
- **Node Tùy biến (Custom Sensor Node - Task 5)**: Một mạch STM32 đóng vai trò thu thập dữ liệu từ cảm biến đặc thù và đẩy lên mạng CAN.

## 4.5 Cấu hình trên mạch điều khiển trung tâm (ArduPilot FC)

Để ArduPilot nhận diện mạng DroneCAN, cần cấu hình các tham số sau (Task 1 & 3):

```ini
CAN_D1_PROTOCOL = 1        # Kích hoạt giao thức DroneCAN trên cổng CAN 1
CAN_P1_DRIVER = 1          # Bật Driver CAN thứ nhất
GPS_TYPE = 9               # Dùng GPS qua DroneCAN
COMPASS_TYPEMASK = ...     # Bật tính năng nhận Compass qua CAN
NTF_LED_TYPES = ...        # Dùng LED qua CAN (nếu có)
```

## 4.6 Định hướng nghiên cứu cho Đồ án

Với phần cứng **STM32**, mục tiêu của bạn ở Task 4 là:
1. Nắm rõ cách thiết lập một bus CAN (Wiring: CAN-H nối CAN-H, CAN-L nối CAN-L, cần điện trở cuối (terminating resistor) 120 ohm ở hai đầu bus).
2. Hiểu cấu trúc Message Type ID (DSDL - DroneCAN Specification Data Language) để chuẩn bị cho việc đóng gói dữ liệu cảm biến mới (Task 5).
