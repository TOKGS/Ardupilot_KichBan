# TỔNG QUAN VÀ GIẢI THÍCH CẤU TRÚC DỰ ÁN (DRONEEXE)

Tài liệu này giải thích chi tiết toàn bộ các hạng mục phần mềm đã hoàn thành, cấu trúc thư mục và cách hệ thống hoạt động. Đây là nền tảng để bạn nắm rõ dự án trước khi tiến hành ráp nối phần cứng thật.

---

## 1. MÔ HÌNH HỆ THỐNG PHẦN MỀM (ARCHITECTURE)

Dự án hiện tại là một hệ thống **Backend (Server) đóng vai trò làm Trạm điều khiển trung tâm (Ground Control Station - GCS)**. 

**Luồng hoạt động:**
1. Backend (Python/FastAPI) chạy trên Laptop.
2. Drone (hoặc SITL giả lập) phát tín hiệu Telemetry qua cổng Serial/UDP/TCP.
3. Backend kết nối vào cổng đó, liên tục dịch các lệnh MAVLink (ngôn ngữ chuẩn của Drone) qua lại.
4. Người dùng (hoặc AI) có thể gọi các API Web (REST API) đơn giản như `POST /api/takeoff` để điều khiển drone thay vì phải tự code giao thức MAVLink phức tạp.

---

## 2. GIẢI THÍCH CHI TIẾT CÁC THƯ MỤC & FILE ĐÃ LÀM

### 📂 Thư mục `backend/` (Lõi xử lý trung tâm)
Đây là toàn bộ mã nguồn của Server, được viết bằng Python 3.12 và FastAPI.

- **`main.py`**: Điểm khởi chạy của Server. Chứa định tuyến (Routing) cho hơn 20 API như cất cánh, hạ cánh, đi tới điểm, kết nối, ngắt kết nối.
- **`requirements.txt`**: Danh sách 24 thư viện cần thiết (FastAPI, pymavlink, uvicorn...) để Backend hoạt động.

#### 📁 `backend/handlers/` (Khối Giao tiếp Drone)
Khối này làm nhiệm vụ "phiên dịch" lệnh.
- **`base_handler.py`**: Chứa bộ khung (Interface) tiêu chuẩn. Bất kể sau này bạn dùng Drone gì (ArduPilot hay DJI), đều phải tuân theo bộ khung lệnh cất/hạ cánh này.
- **`mavlink_handler.py`**: File quan trọng nhất! Chứa toàn bộ logic giao tiếp với ArduPilot/PX4 thông qua thư viện `pymavlink`. Xử lý việc đổi Mode (Guided, Loiter), Arm/Disarm, Set Velocity (gửi vận tốc), và đọc Telemetry (GPS, pin, cao độ).
- **`dji_handler.py`**: (Mở rộng) Nếu bạn muốn test với drone đồ chơi DJI Tello qua WiFi, có thể dùng file này.

#### 📁 `backend/connections/` (Khối Kết nối Vật lý)
- **`connection_manager.py`**: Quản lý đường truyền. Cho phép Backend mở kết nối TCP/UDP (nếu qua ESP32/WiFi) hoặc mở cổng COM Serial (nếu cắm cáp Telemetry trực tiếp).

#### 📁 `backend/mission/` (Khối Nhiệm vụ Tự động - Waypoints)
Khối này cho phép bạn vẽ sẵn một đường bay (gồm nhiều điểm) trên máy tính rồi nạp xuống drone.
- **`mission_models.py`**: Định nghĩa cấu trúc dữ liệu của 1 Điểm (Vĩ độ, Kinh độ, Độ cao, Tốc độ).
- **`mission_planner.py`**: Chức năng Save/Load các kịch bản bay ra file `.json` (được lưu tự động vào thư mục `missions/` ở ngoài).
- **`mission_executor.py`**: Máy trạng thái (State machine) để ra lệnh cho drone bay tuần tự từ Điểm 1 đến Điểm 2, tự động báo cáo khi đến nơi.

#### 📁 `backend/stream/` (Khối Xử lý Video)
- **`video_server.py`**: Dành cho tính năng mở rộng. Có thể nhận luồng video (stream) từ camera drone và phát lại trên giao diện Web.

---

### 📂 Thư mục `scripts/` (Khối Công cụ tự động hóa)
Đây là các file `.bat` và `.py` giúp bạn chạy các chức năng nhanh chóng thay vì gõ lệnh thủ công.

- **`start_backend.bat`**: Bật cái này là Server tự động chạy lên. Nó thông minh ở chỗ: nếu máy bạn chưa cài môi trường Python ảo (`.venv`), nó sẽ tự động dùng công cụ `uv` để tải Python 3.12, tạo môi trường ảo và cài toàn bộ thư viện trong `requirements.txt`.
- **`start_sitl.bat`**: Dùng để kích hoạt drone giả lập (SITL) trên máy tính. 
- **`test_sitl.py`**: Kịch bản kiểm thử (Test). Chạy file này, nó sẽ tự động kết nối vào mô phỏng, tự arm động cơ, cất cánh lên 5m, bay thử 20m rồi tự hạ cánh. Sau khi test xong nó lưu kết quả ra thư mục `test_results/`.
- **`demo_guided.py`**: Chứa 4 kịch bản bay Demo để bạn điều khiển drone bằng lệnh trực tiếp. Rất hữu ích để kiểm tra thuật toán nhắm mục tiêu (Goto) hoặc bay theo Vector vận tốc (Velocity).
- **`configure_safety.py`**: Kịch bản "bắn" các tham số an toàn vào Flight Controller. Ví dụ: Set chế độ tự bay về (RTL) khi mất sóng, hoặc tự hạ cánh khi pin yếu. Cực kỳ quan trọng trước khi mang drone đi bay thật.

---

### 📂 Thư mục `docs/` (Khối Tài liệu Đồ án)
Các file tài liệu nghiên cứu đã được tóm tắt kỹ càng để bạn đưa vào báo cáo và hướng dẫn thiết lập phần cứng.

- **`task1_hardware.md`**: Sơ đồ đi dây, cách các linh kiện (Motor, ESC, GPS, Receiver) kết nối vào Flight Controller.
- **`task2_ardupilot_architecture.md`**: Phân tích chuyên sâu về mã nguồn ArduPilot. Trình bày cách vòng lặp 400Hz hoạt động, bộ lọc EKF3, và hệ thống tham số.
- **`task3_firmware_autotune.md`**: Các bước chi tiết từ lúc flash firmware, calibrate (la bàn, gia tốc) cho đến cách bay Auto-tune để drone tự học các hệ số PID.
- **`task4_dronecan.md`**: Lý thuyết về giao thức CAN Bus nội bộ, lý do vì sao nó chống nhiễu tốt hơn UART.
- **`task5_ap_peripheral.md`**: Phân tích cách biến một mạch STM32 thành nút cảm biến, chạy chung hệ sinh thái AP_Peripheral.
- **`task7_companion_computer.md`**: Phân tích mô hình bạn đang định dùng: STM32 -> ESP32 -> Laptop Server. Đánh giá cách cấu hình baudrate và failsafe.

---

### 📂 Các thư mục tự động sinh ra
- **`.venv/`**: Thư mục chứa môi trường Python 3.12 độc lập. (Không bao giờ cần chỉnh sửa).
- **`missions/`**: Chứa các kịch bản bay định dạng JSON do hệ thống tự sinh ra.
- **`test_results/`**: Chứa log (lịch sử) các đợt chạy test SITL.

---

## 3. LỜI KHUYÊN KẾT NỐI VỚI PHẦN CỨNG 

Khi bạn làm việc với bên cung cấp linh kiện, đây là những thứ bạn đã có phần mềm hỗ trợ sãn và chỉ cần mua đồ về ráp:
1. **STM32 Flight Controller**: Chắc chắn phải có tối thiểu 2 cổng UART rảnh (1 cho GPS, 1 cho Telemetry nối ra ESP32).
2. **ESP32**: Chỉ cần nạp firmware **MavESP8266** hoặc viết code nối Serial-to-UDP đơn giản, Backend của chúng ta (trong `connection_manager.py`) đã sẵn sàng bắt sóng UDP từ ESP32.
3. **Sensor CAN**: Cấu trúc AP_Peripheral đã được nghiên cứu sẵn, phần cứng nên ưu tiên mạch STM32F103 hoặc tương đương có tích hợp sẵn chip CAN Transceiver.
