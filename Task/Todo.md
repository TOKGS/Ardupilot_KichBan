# DRONEEXE — Todo & Tiến độ đồ án

## Mục tiêu đồ án
> Làm chủ quy trình cấu hình, tối ưu hóa hiệu năng bay và mở rộng tính năng phần cứng/phần mềm cho UAV dựa trên nền tảng mã nguồn mở (ArduPilot/PX4).

### 3 Mục tiêu lõi
1. **PID / Auto-tune** — Thiết lập thông số hệ thống, tối ưu bộ điều khiển bay PID
2. **AP_Peripheral / Hardware ecosystem** — Lập trình module cảm biến tùy biến qua giao thức nội bộ (CAN/UAVCAN)
3. **Guided mode / Companion Computer** — Giao tiếp real-time FC ↔ Companion PC, nền tảng cho AI tự hành

---

## ✅ Đã hoàn thành

### Environment & Project Setup
- [x] Cấu trúc thư mục project (`backend/`, `docs/`, `scripts/`)
- [x] Python 3.12 venv (`uv venv`) — tránh lỗi Python 3.14 incompatible
- [x] Cài 24 dependencies: FastAPI, pymavlink, opencv-python, pydantic, loguru...
- [x] Verify backend server chạy OK (`http://localhost:8000`)

### Backend — Drone Communication Layer (Mục tiêu 3)
- [x] `backend/handlers/base_handler.py` — Abstract interface thống nhất cho mọi drone type
- [x] `backend/handlers/mavlink_handler.py` — ArduPilot/PX4: connect, arm, takeoff, goto, velocity, mission upload, telemetry
- [x] `backend/handlers/dji_handler.py` — DJI Tello: takeoff, RC control, video stream
- [x] `backend/connections/connection_manager.py` — UDP, TCP, Serial, WiFi connections
- [x] `backend/mission/mission_models.py` — Pydantic models (Waypoint, Mission, API schemas)
- [x] `backend/mission/mission_planner.py` — Mission CRUD, JSON persistence
- [x] `backend/mission/mission_executor.py` — Sequential & native mission execution
- [x] `backend/stream/video_server.py` — MJPEG video streaming
- [x] `backend/main.py` — FastAPI app: 20+ REST endpoints + WebSocket telemetry

### Tài liệu nghiên cứu
- [x] `docs/task1_hardware.md` — Cấu trúc phần cứng quadcopter, wiring diagram, checklist linh kiện
- [x] `docs/task2_ardupilot_architecture.md` — Kiến trúc ArduPilot: HAL, AP_Scheduler, EKF3, PID, AP_Param, Flight Modes
- [x] `docs/task3_firmware_autotune.md` — Flash firmware, calibration checklist, Auto-tune PID guide

### Scripts thực thi
- [x] `scripts/start_backend.bat` — Khởi động backend server (auto-create venv)
- [x] `scripts/start_sitl.bat` — Khởi động ArduPilot SITL simulator
- [x] `scripts/demo_guided.py` — 4 demo Guided mode: basic control, goto GPS, velocity, mode switching
- [x] `scripts/test_sitl.py` — SITL automated test suite (6 tests) + telemetry log
- [x] `scripts/configure_safety.py` — Safety parameter config: failsafe, geofence, companion computer

---

## 🔄 Đang làm / Cần hoàn thiện

### Mục tiêu 1: PID & Auto-tune
- [ ] Checklist bay thử lần đầu (first hover)
- [ ] Script phân tích log `.bin` sau Auto-tune (plot PID response)
- [ ] Tài liệu cấu hình tham số ESC (DShot, BLHeli_32/AM32)

### Mục tiêu 2: AP_Peripheral / CAN bus
- [ ] `docs/task4_dronecan.md` — Tài liệu giao thức DroneCAN / UAVCAN
- [ ] `docs/task5_ap_peripheral.md` — Framework AP_Peripheral, cách tạo CAN node
- [ ] Template code AP_Peripheral (STM32 + CAN transceiver)
- [ ] Driver cảm biến tùy biến *(cần biết loại cảm biến)*

### Mục tiêu 3: Companion Computer & Guided Mode
- [ ] `docs/task7_companion_computer.md` — Hướng dẫn setup Laptop làm Server điều khiển ↔ FC (qua Telemetry/ESP32)
- [ ] Heartbeat monitoring + auto-failsafe khi mất kết nối CC
- [ ] HITL (Hardware-in-the-Loop) setup guide

### Task 8: SITL Test
- [ ] Chạy `test_sitl.py` với SITL thực tế và verify kết quả
- [ ] Script record + replay telemetry

### Task 10: Báo cáo
- [ ] Script phân tích log bay thực tế (`.bin` → matplotlib charts)
- [ ] Đo latency Laptop → FC → motor response
- [ ] Template báo cáo kỹ thuật

---

## ❓ Cần input từ bạn

Đã nhận thông tin phần cứng:
- **Flight Controller & Peripheral**: STM32
- **Module phụ trợ / Kết nối**: ESP32
- **Companion Computer**: Laptop đóng vai trò Server điều khiển

---

## 📁 Cấu trúc project hiện tại

```
DRONEEXE/
├── backend/
│   ├── main.py                      ✅ FastAPI app
│   ├── handlers/
│   │   ├── base_handler.py          ✅ Abstract interface
│   │   ├── mavlink_handler.py       ✅ ArduPilot/PX4
│   │   └── dji_handler.py           ✅ DJI Tello
│   ├── connections/
│   │   └── connection_manager.py    ✅ UDP/TCP/Serial/WiFi
│   ├── mission/
│   │   ├── mission_models.py        ✅ Pydantic models
│   │   ├── mission_planner.py       ✅ Mission CRUD
│   │   └── mission_executor.py      ✅ Mission execution
│   ├── stream/
│   │   └── video_server.py          ✅ MJPEG stream
│   └── requirements.txt             ✅
├── docs/
│   ├── task1_hardware.md            ✅ Hardware & wiring
│   ├── task2_ardupilot_architecture.md  ✅ ArduPilot deep-dive
│   └── task3_firmware_autotune.md   ✅ Flash & Auto-tune
├── scripts/
│   ├── start_backend.bat            ✅
│   ├── start_sitl.bat               ✅
│   ├── demo_guided.py               ✅ Guided mode demo
│   ├── test_sitl.py                 ✅ Automated tests
│   └── configure_safety.py          ✅ Safety params
├── missions/                        (auto-created, lưu JSON)
├── test_results/                    (auto-created, lưu kết quả test)
├── .venv/                           ✅ Python 3.12 env
└── Task.md                          (mô tả 10 nhiệm vụ)
```
