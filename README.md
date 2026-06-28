# DRONEEXE - Hệ thống Điều khiển Drone ArduPilot

Dự án nghiên cứu điều khiển drone 4 cánh sử dụng nền tảng mã nguồn mở ArduPilot, giao tiếp qua giao thức MAVLink.

## Cài đặt

### 1. Cài Python & Thư viện
```bash
python -m venv .venv
.venv\Scripts\activate
pip install pymavlink loguru
```

### 2. Cài ArduCopter SITL (Mô phỏng)
- Tải ArduCopter.exe từ: https://firmware.ardupilot.org/Tools/MissionPlanner/sitl/
- Đặt vào thư mục bất kỳ (ví dụ: `C:\SITL\`)
- Cài Mission Planner từ: https://ardupilot.org/planner/docs/mission-planner-installation.html

### 3. Cài PlatformIO (cho firmware ESP32/STM32)
- Cài Extension "PlatformIO IDE" trong VSCode

## Chạy mô phỏng

### Bước 1: Khởi động 4 drone ảo
```bash
.venv\Scripts\python.exe scripts\start_swarm.py
```

### Bước 2: Kết nối Mission Planner
Mở Mission Planner → bấm `Ctrl+T` → thêm kết nối TCP tới `127.0.0.1:5770`, `5780`, `5790`, `5800`

### Bước 3: Chạy kịch bản bay
```bash
# Test 1 drone cơ bản
.venv\Scripts\python.exe scripts\test_sitl.py

# Đội hình vuông 4 drone
.venv\Scripts\python.exe scripts\demo_swarm_square.py

# Bay tốc độ cao 120km/h
.venv\Scripts\python.exe scripts\demo_swarm_highspeed.py

# Ôm cua + thả pháo sáng
.venv\Scripts\python.exe scripts\demo_swarm_curve_flare.py
```

## Cấu trúc dự án

```
DRONEEXE/
├── core/                          ← Lõi giao tiếp MAVLink (Python)
│   ├── base_handler.py            ← Kiểu dữ liệu: FlightMode, TelemetryData
│   └── mavlink_handler.py         ← Kết nối, ARM, Takeoff, Goto, Velocity, RTL
│
├── scripts/                       ← Kịch bản test mô phỏng SITL
│   ├── start_swarm.py             ← Khởi động 4 SITL cùng lúc
│   ├── test_sitl.py               ← Test 1 drone cơ bản
│   ├── demo_swarm_square.py       ← Đội hình vuông
│   ├── demo_swarm_curve_flare.py  ← Ôm cua + pháo sáng
│   ├── demo_swarm_highspeed.py    ← Bay 120km/h
│   └── configure_safety.py        ← Cài FailSafe
│
├── firmware/                      ← Code C/C++ cho vi điều khiển (PlatformIO)
│   ├── esp32_telemetry/           ← ESP32 WiFi-UART bridge
│   └── stm32_sensor/              ← STM32 đọc cảm biến (chờ phần cứng)
│
├── docs/                          ← Tài liệu nghiên cứu
└── Task/                          ← Quản lý tiến độ đồ án
```

## Thư viện Python cần thiết
- `pymavlink` - Giao tiếp MAVLink
- `loguru` - Logging
