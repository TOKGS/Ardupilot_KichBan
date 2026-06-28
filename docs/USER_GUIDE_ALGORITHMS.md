# GIẢI THÍCH CHUYÊN SÂU: THUẬT TOÁN ĐIỀU KHIỂN CỦA ARDUPILOT / PX4 VÀ MISSION PLANNER

Tài liệu này giải thích cách phần mềm Mission Planner (và các đoạn code Python của chúng ta) can thiệp vào thuật toán điều khiển bay của ArduPilot và PX4 để ra lệnh cho drone.

---

## 1. Bản chất của Mission Planner và MAVLink
Nhiều người lầm tưởng Mission Planner là phần mềm "lái" drone. Thực chất **KHÔNG PHẢI**.
- **Mission Planner** chỉ là một trạm mặt đất (Ground Control Station - GCS).
- Nó giao tiếp với Drone thông qua giao thức **MAVLink** (Micro Air Vehicle Link).
- Nhiệm vụ của Mission Planner (hay code Python của chúng ta) chỉ là **"Gửi Mục Tiêu" (Target)** và **"Cập nhật Tham số" (Params)**.
- Người thực sự "lái" và giữ thăng bằng cho chiếc drone là bộ não vi điều khiển (Flight Controller) chạy firmware **ArduPilot** hoặc **PX4** nằm trên máy bay.

---

## 2. Kiến trúc Thuật toán Điều khiển (Cascaded PID Controller)
ArduPilot và PX4 sử dụng thuật toán **PID vòng lặp lồng nhau (Cascaded PID)**. Bạn có thể hình dung nó như những lớp vỏ hành tây, lớp ngoài cùng bọc lớp bên trong:

`Lệnh từ Mission Planner` ➔ `Vòng lặp Vị trí (Position)` ➔ `Vòng lặp Vận tốc (Velocity)` ➔ `Vòng lặp Góc nghiêng (Attitude)` ➔ `Vòng lặp Tốc độ góc (Rate)` ➔ `Motor (ESC)`

### Diễn giải quá trình thực thi lệnh `goto(Vĩ độ, Kinh độ)`:
Khi kịch bản Python của chúng ta gửi lệnh `goto` (hay khi bạn click chuột phải chọn "Fly to here" trên Mission Planner), đây là những gì diễn ra bên trong thuật toán của drone:

1. **Bộ điều khiển Vị trí (Position Controller):**
   - Nhận tọa độ GPS mục tiêu. Tính toán khoảng cách từ hiện tại đến mục tiêu (Error).
   - Áp dụng thuật toán PID (chủ yếu là khâu P) để dịch khoảng cách này thành **Yêu cầu Vận tốc (Desired Velocity)**.
   
2. **Bộ điều khiển Vận tốc (Velocity Controller):**
   - So sánh Vận tốc yêu cầu với Vận tốc hiện tại (đọc từ GPS/Gia tốc kế).
   - Áp dụng PID để xuất ra **Yêu cầu Góc nghiêng (Desired Pitch/Roll)**. Khúc này bị giới hạn bởi tham số `WPNAV_SPEED` (Tốc độ tối đa) và `WPNAV_ACCEL` (Gia tốc).
   
3. **Bộ điều khiển Góc nghiêng (Attitude Controller):**
   - So sánh Góc nghiêng yêu cầu với Góc nghiêng thực tế (đọc từ Gyro/IMU).
   - Tính toán xem cần xoay lật bao nhiêu độ trên giây. Ở bước này, thuật toán sẽ bị chặn lại bởi giới hạn an toàn `ANGLE_MAX` (thường là 30 độ). Đó là lý do trong script đua xe `120km/h`, chúng ta phải ép `ANGLE_MAX` lên 60 độ!
   
4. **Bộ điều khiển Tốc độ góc (Rate Controller):**
   - Xử lý cực nhanh (ở tần số 400Hz). Tính toán dòng điện cần thiết để bơm vào 4 động cơ (Motor PWM) để ép drone nghiêng đúng góc.

---

## 3. Khác biệt cốt lõi giữa ArduPilot và PX4

Dù dùng chung giao thức MAVLink và cùng chạy trên phần cứng Pixhawk, nhưng triết lý thuật toán của 2 firmware này có đôi chút khác biệt mà người lập trình cần nhớ:

### A. Tên Chế độ bay tự động (Autonomous Modes)
- **ArduPilot:** Sử dụng chế độ **`GUIDED`** để nhận lệnh tọa độ/vận tốc từ máy tính ngoại vi (Mission Planner hoặc Raspberry Pi).
- **PX4:** Sử dụng chế độ **`OFFBOARD`**. (Thuật toán PX4 đòi hỏi phải gửi lệnh liên tục ở tần số tối thiểu 2Hz thì nó mới cho phép vào chế độ Offboard, nếu không nó sẽ tự ngắt vì lý do an toàn).

### B. Hệ thống Tham số (Parameters)
Khi muốn ép thuật toán chạy nhanh hơn (giống các kịch bản Swarm của chúng ta), tên tham số của 2 hệ thống là hoàn toàn khác nhau:
- **Tốc độ di chuyển ngang (Horizontal Speed):**
  - ArduPilot: Can thiệp vào `WPNAV_SPEED` (đơn vị: cm/s).
  - PX4: Can thiệp vào `MPC_XY_CRUISE` hoặc `MPC_XY_VEL_MAX` (đơn vị: m/s).
- **Tốc độ leo dốc (Climb Rate):**
  - ArduPilot: `WPNAV_SPEED_UP`
  - PX4: `MPC_Z_VEL_MAX_UP`
- **Giới hạn Góc nghiêng (Tilt Limit):**
  - ArduPilot: `ANGLE_MAX` (đơn vị: centi-degrees).
  - PX4: `MPC_TILTMAX_AIR` (đơn vị: degrees).

---

## 4. Tóm lược quá trình mô phỏng Swarm
Khi bạn chạy các đoạn code Python mô phỏng bầy đàn vừa rồi:
1. Python đóng vai trò là **Nhiều GCS cùng lúc** (GCS giả lập thay cho Mission Planner).
2. Chúng ta ra lệnh chuyển sang mode `GUIDED`.
3. Chúng ta can thiệp trực tiếp vào bộ điều khiển Vận tốc và Góc nghiêng thông qua lệnh MAVLink `PARAM_SET` (tăng `WPNAV_SPEED` và `ANGLE_MAX`).
4. Bơm liên tục các tọa độ GPS vào bộ điều khiển Vị trí thông qua lệnh `SET_POSITION_TARGET_GLOBAL_INT`.
5. Firmware ArduPilot trên mỗi chiếc drone ảo sẽ tự động chạy qua 4 vòng lặp PID kể trên để tính toán tốc độ quay ảo cho từng motor, qua đó vẽ lên đường cong nghệ thuật hoặc đội hình hình vuông mà bạn đã thấy!
