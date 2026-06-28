# Bài Học Đúc Kết: Giả Lập & Điều Khiển Bầy Đàn (Swarm)

Tài liệu này lưu lại các kinh nghiệm quan trọng rút ra trong quá trình thiết lập và điều khiển cùng lúc nhiều drone ảo (SITL) trên Windows kết hợp với Mission Planner.

## 1. Vấn đề Xung đột Cổng mạng (Port Conflict)
- **Nguyên nhân:** Khi Mission Planner kết nối với 1 drone ảo, nó sẽ chiếm dụng **cổng TCP chính** của drone đó (ví dụ: `5760`, `5770`). Nếu code Python của ta cố gắng cắm vào cổng này sẽ bị lỗi `[WinError 10061] Connection Refused`.
- **Cách khắc phục:** ArduCopter luôn tự động mở ra các **cổng phụ (cửa sau)** cộng thêm 2 hoặc 3 đơn vị. Thay vì kết nối vào cổng chính, code Python (GCS thứ 2) phải kết nối vào các cổng phụ.
  - Ví dụ: Mission Planner chiếm `5770` -> Python dùng `5772`.
  - Ví dụ: Mission Planner chiếm `5780` -> Python dùng `5782`.

## 2. Vấn đề kẹt Instance 0
- **Nguyên nhân:** Tab "Simulation" mặc định của Mission Planner sử dụng `Instance 0` (tương đương cổng `5760`). Quá trình này thường xuyên tạo file rác hoặc khóa (lock) dữ liệu, khiến việc bật lại Instance 0 bằng script hay bị lỗi crash.
- **Cách khắc phục:** Trong script `start_swarm.py`, ta cố tình **bỏ qua Instance 0**, chỉ bắt đầu bật từ `Instance 1` đến `Instance 4` (tương ứng với các cổng `5770, 5780, 5790, 5800`). Điều này giúp hệ thống sạch sẽ và không bao giờ đụng chạm với Mission Planner.

## 3. Mẹo giao diện Mission Planner (Ctrl + T)
- Nút "Connect" trên Mission Planner chỉ có tác dụng bật/tắt 1 kết nối hiện tại.
- Để xem được nhiều drone (Swarm) trên cùng một bản đồ mà không dùng nút Swarm mặc định hay bị lỗi, ta sử dụng phím tắt **`Ctrl + T`**.
- Phím này giúp mở ra một bảng kết nối mới chồng lên kết nối cũ. Ta có thể add lần lượt 4 cổng `5770, 5780, 5790, 5800` để hiện đủ 4 chiếc drone.

## 4. Lỗi thuộc tính Pymavlink
- Trong code backend, đối tượng kết nối pymavlink nguyên thủy được lưu ở biến private `_mavconn` chứ không phải `master`.
- Khi cần gửi các lệnh can thiệp sâu (như đổi tham số tốc độ, góc nghiêng), ta phải dùng: `handler._mavconn.param_set_send(...)`.

---

## 5. Quy trình CHUẨN để chạy Test Swarm

Để biểu diễn khả năng bay bầy đàn, hãy thực hiện đúng theo thứ tự sau để tránh mọi lỗi xung đột:

### Bước 1: Khởi động bầy Drone ảo
- **TẮT HOÀN TOÀN** Mission Planner (nếu đang mở).
- Mở Terminal trong VSCode, chạy lệnh:
  ```bash
  .venv\Scripts\python.exe scripts\start_swarm.py
  ```
- Script này sẽ gọi lõi `ArduCopter.exe` và tạo ra 4 chiếc drone ẩn chạy ngầm ở các cổng `5770, 5780, 5790, 5800`.
- **Lưu ý:** Tuyệt đối không bấm `Ctrl+C` ở Terminal này trừ khi muốn tắt hệ thống.

### Bước 2: Hiển thị lên Mission Planner (Tùy chọn nhưng nên làm cho đẹp)
- Mở phần mềm Mission Planner (bỏ qua tab Simulation).
- Chọn kết nối **TCP**, bấm Connect, nhập `127.0.0.1` và port `5770`.
- Bấm **`Ctrl + T`** -> chọn TCP -> nhập port `5780`.
- Lặp lại **`Ctrl + T`** cho port `5790` và `5800`.
- Lúc này bản đồ sẽ có 4 chiếc drone.

### Bước 3: Chạy Kịch bản Điều khiển
- Mở **Terminal thứ 2** trong VSCode.
- Chạy 1 trong 2 kịch bản sau:

**Kịch bản 1: Đua siêu tốc (120km/h) và bẻ lái gắt:**
```bash
.venv\Scripts\python.exe scripts\demo_swarm_highspeed.py
```

**Kịch bản 2: Xếp đội hình hình vuông (Square Formation):**
```bash
.venv\Scripts\python.exe scripts\demo_swarm_square.py
```

- Code Python sẽ tự động chui vào các cổng phụ (`5772, 5782, 5792, 5802`) để ra lệnh, trong khi Mission Planner vẫn lấy luồng dữ liệu từ cổng chính để vẽ mượt mà lên bản đồ!

---

## 6. Cách tìm và phân bổ Port (Cổng) cho Drone

Khi làm việc với mô phỏng bầy đàn (Swarm), việc hiểu và quản lý Port là bắt buộc để không bị đụng độ.

### Nguyên tắc tính Port của ArduPilot SITL
ArduPilot SITL sử dụng biến **Instance** (`-I`) để tự động tính toán ra cụm 3 cổng cho mỗi chiếc drone theo công thức:
- **Cổng chính (Primary):** `5760 + (Instance * 10)`
- **Cổng phụ 1:** `5762 + (Instance * 10)`
- **Cổng phụ 2:** `5763 + (Instance * 10)`

Ví dụ, nếu bạn khởi động drone với tham số `-I 5` (Instance 5):
- Cổng chính = 5760 + 50 = `5810` (Dành cho Mission Planner)
- Cổng phụ 1 = 5762 + 50 = `5812` (Dành cho code Python / GCS thứ 2)

### Làm sao để biết một Port có đang bị chiếm hay không?
Nếu bạn bật Drone lên mà code không kết nối được, rất có thể Port đó đang bị phần mềm khác (chẳng hạn một cửa sổ Mission Planner quên chưa tắt) chiếm giữ.

**Cách kiểm tra trên Windows:**
1. Mở Terminal (Command Prompt hoặc PowerShell).
2. Gõ lệnh kiểm tra mạng:
   ```bash
   netstat -ano | findstr <số_port>
   ```
   *(Ví dụ: `netstat -ano | findstr 5770`)*
3. **Đọc kết quả:**
   - Nếu Terminal không hiện ra gì (trống không) -> Port đang **trống (Free)**, bạn có thể thoải mái sử dụng.
   - Nếu Terminal hiện ra dòng có chữ **`LISTENING`** -> Port đang bị phần mềm khác chiếm. Cột cuối cùng là mã số PID của phần mềm đó. (Bạn có thể dùng lệnh `taskkill /F /PID <số_PID>` để tiêu diệt phần mềm đang chiếm).

### Lời khuyên khi người dùng tự chia Port:
- Đừng dùng Instance 0 (Port 5760) vì nó là "con cưng" mặc định của tab Simulation trong Mission Planner, rất dễ bị kẹt.
- Hãy cấp cho mỗi drone một số Instance khác biệt hoàn toàn, ví dụ Drone A là 1, Drone B là 2, Drone C là 3. Hệ thống sẽ tự động cách nhau 10 đơn vị (5770, 5780, 5790) không bao giờ bị đụng nhau.

---

## 6. BÀI HỌC XƯƠNG MÁU: KHÔNG ĐƯỢC VIẾT CODE THỪA (Over-Engineering)

### Sai lầm đã mắc:
- Viết cả một FastAPI Web Server (`main.py`), Connection Manager, Mission Planner JSON, Video Server, DJI Handler... trong khi **10 nhiệm vụ đồ án không hề yêu cầu Web hay GUI**.
- Vi phạm nguyên tắc **"Simplicity First"** và **"Minimal Impact"**.

### Nguyên nhân gốc:
- **Không hỏi kỹ yêu cầu trước khi code.** Nhảy vào viết ngay theo kiến trúc "sản phẩm thương mại" thay vì đọc kỹ Task.md để hiểu đồ án chỉ cần nghiên cứu + mô phỏng SITL.

### Quy tắc rút ra (BẮT BUỘC tuân thủ từ nay):
1. **Đọc kỹ Task.md / yêu cầu TRƯỚC KHI viết dòng code đầu tiên.**
2. **Hỏi người dùng: "Bạn có cần giao diện Web/App không?"** trước khi tạo Server.
3. **Chỉ viết code mà Task yêu cầu.** Không tự ý mở rộng phạm vi.
4. **Với dự án này:** Chỉ cần `mavlink_handler.py` + `base_handler.py` + `scripts/`. Không cần FastAPI, không cần REST API, không cần Video Server.

