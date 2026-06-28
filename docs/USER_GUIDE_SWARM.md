# HƯỚNG DẪN SỬ DỤNG HỆ THỐNG MÔ PHỎNG BẦY ĐÀN (SWARM)

Tài liệu này hướng dẫn chi tiết cách chạy phần mềm, bật hệ thống mô phỏng, và kích hoạt các kịch bản bay bầy đàn (Swarm) tự động.

## 0. CÀI ĐẶT & CHUẨN BỊ MÔI TRƯỜNG (Dành cho máy mới)

Nếu bạn clone (tải) dự án này sang một máy tính hoàn toàn mới, hãy làm theo các bước sau để cài đặt:

### 1. Cài đặt các phần mềm bắt buộc
- **Python (Bắt buộc):** Tải và cài đặt Python (phiên bản 3.9 trở lên) tại [Python.org](https://www.python.org/downloads/). *(Lưu ý: Khi cài đặt nhớ tích vào ô `Add Python to PATH`).*
- **Mission Planner (Bắt buộc):** Đây là phần mềm điều khiển và chứa lõi mô phỏng (SITL). Tải bản mới nhất tại: [Mission Planner Download](https://firmware.ardupilot.org/Tools/MissionPlanner/MissionPlanner-latest.msi). Cứ cài đặt bình thường (Next liên tục).

### 2. Khởi tạo Môi trường ảo Python (`.venv`)
Môi trường ảo giúp chứa các thư viện riêng biệt cho dự án này mà không làm bẩn hệ điều hành.

1. Mở Terminal trong VSCode (hoặc PowerShell) trỏ vào thư mục `DRONEEXE`.
2. Tạo môi trường ảo bằng lệnh:
   ```bash
   python -m venv .venv
   ```
3. Sau khi tạo xong, thư mục `.venv` sẽ xuất hiện. Kích hoạt nó bằng lệnh:
   ```bash
   .venv\Scripts\activate
   ```
   *(Nếu thành công, bạn sẽ thấy chữ `(.venv)` hiện ở đầu dòng lệnh).*
4. Cài đặt thư viện giao tiếp MAVLink (pymavlink) bằng lệnh:
   ```bash
   pip install pymavlink
   ```
   *(Hoặc chạy lệnh `pip install -r backend/requirements.txt` nếu có).*

Sau khi hoàn tất bước này, máy của bạn đã sẵn sàng 100% để chạy mô phỏng!

---

## 1. Yêu cầu trước khi chạy
- Đảm bảo đã **tắt hoàn toàn phần mềm Mission Planner** trước khi bắt đầu (để tránh lỗi phần mềm này khóa mất cổng mạng 5760).

---

## 2. BƯỚC 1: Khởi động hệ thống Drone Ảo (SITL)
Hệ thống cần tạo ra 4 chiếc drone ảo chạy ngầm trong máy tính trước khi thực thi lệnh bay.

1. Mở Terminal trong VSCode.
2. Chạy lệnh sau:
   ```bash
   .venv\Scripts\python.exe scripts\start_swarm.py
   ```
3. Chờ màn hình hiện chữ: `✅ Đã bật thành công 4 Drones!`.
4. **Lưu ý quan trọng:** Cứ để Terminal này chạy ngầm. Tuyệt đối không bấm `Ctrl+C` hay tắt nó, trừ khi bạn muốn kết thúc buổi thử nghiệm.

---

## 3. BƯỚC 2: Hiển thị Drone lên Bản đồ (Mission Planner)
Bước này giúp bạn nhìn thấy 4 chiếc drone trên bản đồ một cách trực quan, tuy nhiên không bắt buộc (chỉ dành cho mục đích quan sát).

1. Mở phần mềm **Mission Planner** (Không dùng tab Simulation).
2. Ở góc trên bên phải, đổi cổng COM thành **TCP** -> Bấm **CONNECT**.
3. Nhập IP: `127.0.0.1` -> Nhập Port: `5770`. (Lúc này Drone số 1 sẽ hiện ra).
4. Để hiện các chiếc tiếp theo: Nhấp chuột ra chỗ trống, bấm tổ hợp phím **`Ctrl + T`** trên bàn phím.
5. Cửa sổ kết nối lại hiện ra -> Chọn TCP -> `127.0.0.1` -> Nhập Port: `5780`.
6. Lặp lại bước bấm `Ctrl + T` để nhập nốt Port `5790` và `5800`.
7. Lúc này 4 chiếc drone đã nằm sẵn trên bản đồ, chờ lệnh cất cánh.

---

## 4. BƯỚC 3: Chạy các Kịch bản Điều khiển (Demo Scripts)
Mở một **Terminal thứ 2** trong VSCode (không tắt Terminal 1). Bạn có thể chọn chạy 1 trong 3 siêu phẩm kịch bản bay sau đây:

### 🌟 Kịch bản 1: Đua siêu tốc (120km/h) và Bẻ lái gắt
- **Tính năng:** Cất cánh 4 tầng độ cao, ép drone phá vỡ giới hạn góc nghiêng để đạt tốc độ 30m/s (120km/h), sau đó bẻ cua 90 độ cực gắt như drone FPV.
- **Lệnh chạy:**
  ```bash
  .venv\Scripts\python.exe scripts\demo_swarm_highspeed.py
  ```

### 🌟 Kịch bản 2: Nhào lộn Xếp hình Kim cương (Diamond Morphing)
- **Tính năng:** Ban đầu xếp thành Hình Vuông ở 40m. Sau đó vừa leo dốc lên 70m, vừa tăng tốc đột ngột lên 30m/s giữa không trung, và lập tức tính toán biến hình thành Hình Kim Cương (1 con đi đầu, 2 con cánh, 1 con bọc hậu).
- **Lệnh chạy:**
  ```bash
  .venv\Scripts\python.exe scripts\demo_swarm_square.py
  ```

### 🌟 Kịch bản 3: Bay đường cong & Thả pháo sáng nghệ thuật
- **Tính năng:** Dàn trận Hình Kim cương, ôm cua thành một đường vòng cung mượt mà bằng thuật toán Sin/Cos. Sau đó phóng thẳng đúng 30 giây, phanh gấp đứng im giữa không trung và mô phỏng gửi xung PWM nhả chốt thả pháo sáng ăn mừng.
- **Lệnh chạy:**
  ```bash
  .venv\Scripts\python.exe scripts\demo_swarm_curve_flare.py
  ```

---

## 5. BƯỚC 4: Kết thúc và dọn dẹp
1. Sau khi xem chán, bạn đóng phần mềm Mission Planner lại.
2. Quay lại **Terminal 1** (nơi chạy `start_swarm.py`), bấm tổ hợp phím **`Ctrl + C`**.
3. Hệ thống sẽ tự động dọn dẹp và tắt hoàn toàn 4 chiếc drone ảo, giải phóng RAM cho máy tính của bạn. Mọi thứ trở lại bình thường.
