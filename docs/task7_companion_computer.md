# Task 7: Tích hợp hệ thống máy tính đồng hành (Companion Computer - Laptop Server)

## 7.1 Vai trò của Companion Computer (CC)

Theo mô hình đồ án của bạn, **Laptop đóng vai trò là Server điều khiển** (Companion Computer).

**Chức năng:**
- Chạy hệ thống Backend (Python FastAPI) đã được phát triển.
- Nhận telemetry theo thời gian thực từ FC (Flight Controller - STM32).
- Gửi các lệnh điều khiển cấp cao (Guided Mode, Waypoint, Vận tốc) qua giao thức MAVLink.
- (Tương lai) Chạy các thuật toán AI/Machine Learning, xử lý ảnh để tự động tính toán quỹ đạo.

## 7.2 Phương thức kết nối (FC <--> ESP32 <--> Laptop)

Do Laptop khó kết nối dây trực tiếp qua UART khi drone đang bay, việc sử dụng **ESP32 làm module kết nối không dây (WiFi Telemetry Bridge)** là một giải pháp tối ưu cho đồ án.

### Kiến trúc kết nối:

```
[ Mạch Điều Khiển Bay (STM32) ]
          │ (UART: TELEM1 hoặc TELEM2)
          ▼ (Tx/Rx)
[ Module ESP32 ] ---(WiFi TCP/UDP)--> [ Laptop Server (Backend Python) ]
```

### Bước 1: Cấu hình trên Flight Controller (STM32)
Sử dụng cổng UART (ví dụ TELEM1 hoặc TELEM2) để xuất dữ liệu MAVLink cho ESP32.
Tham số cần thiết lập (thông qua Mission Planner):
```ini
SERIAL2_PROTOCOL = 2      # MAVLink2
SERIAL2_BAUD = 921        # 921600 baud (Tốc độ cao nhất, cần ESP32 xử lý kịp)
                          # Có thể giảm xuống 576 hoặc 115 (115200) nếu ESP32 bị quá tải.
```

### Bước 2: Lập trình ESP32 (WiFi Telemetry Bridge)
ESP32 có nhiệm vụ đọc dữ liệu từ UART (từ FC) và đẩy nguyên bản (transparent) qua kết nối WiFi (UDP hoặc TCP) tới Laptop, và ngược lại.

**Firmware khuyến nghị cho ESP32:**
1. **MavESP8266** (hoạt động tốt với cả ESP32): Firmware chuyên dụng của ArduPilot để làm WiFi Telemetry bridge. Có Web UI để cấu hình.
2. Hoặc tự viết code Arduino cơ bản:
   - Khởi tạo `Serial1` nối với FC.
   - Khởi tạo `WiFiUDP`.
   - Trong hàm `loop()`:
     - Nếu có data từ `Serial1` -> gửi `UDP.write()` tới IP Laptop.
     - Nếu có data từ `UDP.parsePacket()` -> gửi `Serial1.write()` tới FC.

### Bước 3: Khởi động Server điều khiển trên Laptop
Hệ thống Backend FastAPI của bạn (viết trong các task trước) hoàn toàn hỗ trợ kết nối qua UDP/TCP.

1. Đảm bảo ESP32 và Laptop kết nối cùng mạng WiFi (Hoặc ESP32 phát WiFi AP, Laptop kết nối vào).
2. Chạy backend bằng lệnh: `scripts\start_backend.bat`
3. Gọi API kết nối (qua Swagger UI http://localhost:8000/docs hoặc Python script):
```json
// POST /api/connect
{
  "drone_type": "ardupilot",
  "connection_string": "udp:0.0.0.0:14550" // Hoặc IP:Port của ESP32 nếu dùng TCP
}
```

## 7.3 Cơ chế điều khiển cấp cao từ Server

Khi kết nối được thiết lập, Laptop sẽ giao tiếp với FC như một Trạm điều khiển mặt đất (GCS) bằng MAVLink.

1. **Gửi nhịp tim (Heartbeat)**: Backend (qua `pymavlink`) sẽ tự động gửi heartbeat định kỳ. FC nhận ra có GCS đang online.
2. **Kích hoạt Guided Mode**: Server gửi lệnh `MAV_CMD_DO_SET_MODE` đổi sang GUIDED.
3. **Điều khiển Vận tốc / Tọa độ (Kinematics)**:
   - Server tính toán quỹ đạo (dựa trên thuật toán hoặc input giả lập).
   - Gửi lệnh `SET_POSITION_TARGET_LOCAL_NED` (Điều khiển vận tốc không gian 3 chiều).
   - Module `mission_executor.py` và `mavlink_handler.py` đã cài đặt sẵn các hàm này (`goto()`, `set_velocity()`).

## 7.4 Cấu hình an toàn cho Companion Computer (Task 9 - FailSafe)

Rất quan trọng khi dùng Laptop điều khiển từ xa qua WiFi: Cần xử lý trường hợp mất sóng WiFi hoặc Server bị crash.

Cấu hình tham số Fail-Safe (đã có trong `configure_safety.py`):
```ini
FS_GCS_ENABLE = 1         # Bật bảo vệ mất kết nối MAVLink/Heartbeat.
FS_GCS_TIMEOUT = 3        # Nếu 3 giây không nhận được lệnh từ Laptop.
                          # Hành động mặc định: Drone sẽ chuyển sang chế độ RTL (Return to Launch) hoặc LAND.
```
Điều này đảm bảo khi tín hiệu ESP32-Laptop đứt, drone sẽ tự động quay về an toàn.
