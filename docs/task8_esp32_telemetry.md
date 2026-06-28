# HƯỚNG DẪN CHẾ TẠO MẠCH TELEMETRY WIFI BẰNG ESP32 CÓ ANTEN

Sử dụng ESP32 kết hợp với Anten ngoài (như bản ESP32-WROOM-32U) là phương án tuyệt vời nhất để cân bằng giữa **Độ trễ thấp (Low Latency)**, **Băng thông cao**, và **Chi phí siêu rẻ**. ESP32 sẽ biến cổng Serial (UART) của Drone thành mạng WiFi UDP tốc độ cao để Laptop kết nối trực tiếp.

Dưới đây là quy trình chi tiết từng bước từ hàn mạch, nạp code cho đến cấu hình trên ArduPilot.

---

## 1. Chuẩn bị Phần Cứng
1. **Module ESP32:** Nên chọn loại **ESP32-WROOM-32U** (chữ "U" nghĩa là có cổng cắm Anten ngoài IPEX). Tránh dùng loại anten khắc trên board mạch vì tầm sóng rất ngắn.
2. **Anten:** Mua một chiếc Anten 2.4GHz dẹt hoặc râu có đầu cắm IPEX (U.FL) để cắm vào ESP32.
3. **Mạch giảm áp (BEC 5V):** ESP32 dùng nguồn 3.3V, nhưng đa số các board ESP32 bán sẵn có tích hợp cổng VIN 5V. Bạn có thể lấy trực tiếp nguồn 5V từ cổng TELEM của mạch Pixhawk.

---

## 2. Đấu dây (Wiring) giữa ESP32 và Pixhawk (ArduPilot)
Bạn sẽ cắm ESP32 vào cổng **TELEM 1** hoặc **TELEM 2** trên mạch Pixhawk.
Chỉ cần đấu 4 sợi dây theo quy tắc chéo (TX cắm RX, RX cắm TX):

| Chân trên cổng TELEM (Pixhawk) | Chân trên mạch ESP32 | Ý nghĩa |
|--------------------------------|----------------------|---------|
| 5V (VCC)                       | 5V / VIN             | Cấp nguồn |
| GND                            | GND                  | Nối đất |
| TX                             | RX2 (Chân 16)        | Pixhawk gửi dữ liệu cho ESP32 |
| RX                             | TX2 (Chân 17)        | ESP32 gửi lệnh điều khiển cho Pixhawk |

---

## 3. Nạp Firmware MAVLink cho ESP32
Để ESP32 hiểu được dữ liệu UART từ Pixhawk và đóng gói nó thành tín hiệu WiFi UDP truyền về Laptop, chúng ta cần nạp một firmware mã nguồn mở tên là **DroneBridge** hoặc **MavESP8266**. Ở đây tôi khuyên dùng **DroneBridge** vì hiệu năng cực kỳ tốt.

**Cách nạp:**
1. Tải ứng dụng [DroneBridge ESP32 Flasher](https://github.com/DroneBridge/ESP32/releases) về máy tính.
2. Cắm cáp USB nối ESP32 với máy tính.
3. Mở phần mềm DroneBridge Flasher, chọn đúng cổng COM của ESP32.
4. Bấm Flash và chờ đến khi chạy xong 100%.

---

## 4. Cấu hình Tham số (Parameters) trên ArduPilot
Sau khi cắm ESP32 vào cổng TELEM 1 (hoặc 2), bạn cắm cáp USB từ Pixhawk vào máy tính để mở Mission Planner, vào tab **Config -> Full Parameter List** để kích hoạt nó.

Giả sử bạn cắm vào cổng **TELEM 2 (tương ứng với Serial 2)**, hãy chỉnh các tham số sau:
- `SERIAL2_PROTOCOL` = `2` (MAVLink 2 - Bắt buộc để hỗ trợ tốt nhất).
- `SERIAL2_BAUD` = `921` (Tương đương 921600 bps. Tốc độ này cực cao, giúp độ trễ giảm xuống mức tối thiểu thay vì 57600 như mặc định).

Lưu tham số (Write Params) và khởi động lại Pixhawk.

---

## 5. Kết nối Laptop với Drone
1. Cấp pin cho Drone.
2. Lúc này ESP32 sẽ phát ra một mạng WiFi có tên kiểu `DroneBridge_ESP32`.
3. Lấy Laptop kết nối vào WiFi đó (Mật khẩu mặc định thường là `dronebridge`).
4. **Mở Mission Planner:** Thay vì chọn cổng COM, hãy chọn mục **UDP** góc trên bên phải, bấm Connect. Mission Planner sẽ hỏi Port, hãy để nguyên cổng `14550`.
5. Bùm! Dữ liệu bay sẽ tràn về màn hình siêu mượt với độ trễ gần như bằng 0.

---

## 6. Lái Drone bằng code Python (Low Latency)
Bây giờ Laptop của bạn đang kết nối trực tiếp với ESP32 qua WiFi. Hãy dùng chính các đoạn script Python nãy giờ chúng ta viết để lái nó, nhưng đổi chuỗi kết nối từ TCP sang UDP.

Trong code Python, hãy sửa dòng kết nối thành:
```python
# Kết nối qua WiFi tới ESP32 bằng giao thức UDP (Rất nhanh, không bị delay)
await handler.connect("udp:192.168.2.1:14550")
```
*(Lưu ý: IP `192.168.2.1` là địa chỉ mặc định của DroneBridge ESP32).*

Bây giờ bạn có thể thêm tính năng đọc bàn phím máy tính (dùng thư viện `pynput`) và gửi lệnh `set_velocity(vx, vy, vz)` để lái chiếc drone vật lý của bạn y hệt như đang chơi game Need For Speed!
