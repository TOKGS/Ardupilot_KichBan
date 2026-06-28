# Task 2: Nghiên cứu cấu trúc mã nguồn mở ArduPilot

## 2.1 Tổng quan ArduPilot

ArduPilot là nền tảng autopilot mã nguồn mở lớn nhất thế giới, hỗ trợ Copter, Plane, Rover, Sub, và Antenna Tracker.

- **Ngôn ngữ**: C++ (core), Python (tools, GCS)
- **Repo**: https://github.com/ArduPilot/ardupilot
- **License**: GPLv3
- **Supported boards**: 100+ (Pixhawk, CubeOrange, Matek, etc.)

## 2.2 Kiến trúc phần mềm

### Sơ đồ kiến trúc tổng quan

```
┌─────────────────────────────────────────────────────────┐
│                    APPLICATION LAYER                     │
│                                                         │
│   ArduCopter    ArduPlane    ArduRover    ArduSub       │
│   (Copter.cpp)  (Plane.cpp)  (Rover.cpp)  (Sub.cpp)    │
│                                                         │
├─────────────────────────────────────────────────────────┤
│                    LIBRARY LAYER                         │
│                                                         │
│  ┌──────────────┐ ┌─────────────┐ ┌──────────────────┐ │
│  │ NAVIGATION   │ │  ATTITUDE   │ │   SENSORS        │ │
│  │              │ │  CONTROL    │ │                   │ │
│  │ AC_WPNav     │ │ AC_AttCtrl  │ │ AP_InertialSensor│ │
│  │ AC_PosControl│ │ AC_PID      │ │ AP_GPS           │ │
│  │ AP_Mission   │ │ AP_AHRS     │ │ AP_Baro          │ │
│  │ AP_Terrain   │ │ AP_NavEKF   │ │ AP_Compass       │ │
│  └──────────────┘ └─────────────┘ │ AP_RangeFinder   │ │
│                                    │ AP_OpticalFlow   │ │
│  ┌──────────────┐ ┌─────────────┐ └──────────────────┘ │
│  │ COMMUNICATION│ │   SYSTEM    │                       │
│  │              │ │             │                       │
│  │ GCS_MAVLink  │ │ AP_Scheduler│                      │
│  │ AP_SerialMgr │ │ AP_Param    │                       │
│  │ AP_DroneCAN  │ │ AP_Logger   │                       │
│  │ AP_RCProtocol│ │ AP_BoardCfg │                       │
│  └──────────────┘ └─────────────┘                       │
│                                                         │
├─────────────────────────────────────────────────────────┤
│              HARDWARE ABSTRACTION LAYER (AP_HAL)        │
│                                                         │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐          │
│  │ GPIO   │ │ UART   │ │  SPI   │ │  I2C   │          │
│  ├────────┤ ├────────┤ ├────────┤ ├────────┤          │
│  │  PWM   │ │ Timer  │ │  ADC   │ │  CAN   │          │
│  ├────────┤ ├────────┤ ├────────┤ ├────────┤          │
│  │  DMA   │ │ SDMMC  │ │ Flash  │ │ USB    │          │
│  └────────┘ └────────┘ └────────┘ └────────┘          │
│                                                         │
│  Implementations: ChibiOS │ Linux │ SITL │ ESP32       │
└─────────────────────────────────────────────────────────┘
```

### Phân tầng chi tiết

#### 1. AP_HAL (Hardware Abstraction Layer)
- **Vị trí**: `libraries/AP_HAL/`, `libraries/AP_HAL_ChibiOS/`
- **Chức năng**: Trừu tượng hóa phần cứng, cho phép cùng code chạy trên STM32, Linux, hoặc SITL
- **Implementations**:
  - `AP_HAL_ChibiOS` — Board thật (STM32 + ChibiOS RTOS)
  - `AP_HAL_Linux` — Linux SBC (RPi, BBB)
  - `AP_HAL_SITL` — Simulator trên PC

#### 2. Libraries (Sensor Drivers & Controllers)
- **Vị trí**: `libraries/`
- **Naming convention**: `AP_*` = ArduPilot library, `AC_*` = ArduCopter-specific

#### 3. Vehicle Code (Application Layer)
- **Vị trí**: `ArduCopter/`, `ArduPlane/`, `Rover/`
- **Entry point**: `Copter::setup()` → `Copter::loop()`

## 2.3 Cơ chế quản lý luồng thời gian thực

ArduPilot sử dụng **cooperative scheduling** (không preemptive) thông qua `AP_Scheduler`.

### Task Scheduler

```cpp
// Ví dụ từ ArduCopter/Copter.cpp
const AP_Scheduler::Task Copter::scheduler_tasks[] = {
    // Tên hàm                  Tần số (Hz)    Max time (µs)
    SCHED_TASK(rc_loop,               100,     130),    // Đọc RC input
    SCHED_TASK(throttle_loop,          50,      75),    // Throttle control
    SCHED_TASK(update_GPS,             50,     200),    // GPS update
    SCHED_TASK(update_batt_compass,    10,     120),    // Battery & compass
    SCHED_TASK(read_rangefinder,       20,     100),    // Rangefinder
    SCHED_TASK(update_altitude,        10,     100),    // Altitude filter
    SCHED_TASK(three_hz_loop,           3,      75),    // Slow tasks
    SCHED_TASK(compass_cal_update,     100,    100),    // Compass cal
    SCHED_TASK(accel_cal_update,       10,     100),    // Accel cal
    // ... 50+ tasks
};
```

### Luồng xử lý chính

```
Main Loop (400Hz on H7, 400Hz on F4)
│
├── fast_loop() ─── 400Hz ─── [CRITICAL - Real-time]
│   ├── ins.update()              // Đọc IMU (accel + gyro)
│   ├── AHRS.update()            // Update attitude estimate (EKF)
│   ├── attitude_control.rate_controller_run()  // PID rate control
│   └── motors.output()          // Ghi PWM/DShot tới ESC
│
├── AP_Scheduler tasks ─── Cooperative, mỗi task có budget time
│   │
│   ├── 100Hz tasks
│   │   ├── rc_loop()            // Đọc RC input
│   │   └── compass_cal_update()
│   │
│   ├── 50Hz tasks
│   │   ├── update_GPS()         // GPS data processing
│   │   ├── throttle_loop()      // Altitude hold logic
│   │   └── update_flight_mode() // Flight mode state machine
│   │
│   ├── 10Hz tasks
│   │   ├── update_batt_compass()  // Battery monitoring
│   │   ├── update_altitude()      // Altitude EKF
│   │   └── gcs_send_heartbeat()   // MAVLink heartbeat
│   │
│   └── 1-3Hz tasks
│       ├── update_events()        // Failsafe checks
│       ├── gcs_data_stream_send() // Telemetry stream
│       └── update_notify()        // LED/buzzer patterns
│
└── IO Thread (ChibiOS) ─── Separate RTOS thread
    ├── UART DMA transfers
    ├── SPI sensor reads (async)
    └── CAN bus messages
```

### Timing Budget

| Priority | Loop Rate | Budget per call | Ví dụ |
|----------|-----------|----------------|-------|
| **Critical** | 400Hz | 2.5ms max | IMU read, attitude PID, motor output |
| **High** | 100Hz | ~130µs | RC input, compass cal |
| **Medium** | 50Hz | ~200µs | GPS, navigation |
| **Low** | 10Hz | ~120µs | Battery, telemetry |
| **Background** | 1-3Hz | ~75µs | Events, notify |

> ⚠️ Nếu một scheduled task chạy quá budget, scheduler sẽ skip nó trong lần tiếp theo — **không block** fast loop.

## 2.4 Hệ thống quản lý tham số (AP_Param)

### Cơ chế lưu trữ

```
                    ┌───────────────┐
                    │   AP_Param    │
                    │   Registry    │
                    └───────┬───────┘
                            │
              ┌─────────────┼─────────────┐
              │             │             │
        ┌─────┴─────┐ ┌────┴────┐ ┌─────┴─────┐
        │   EEPROM  │ │  Flash  │ │  SD Card  │
        │  (F4/F7)  │ │  (H7)   │ │  (backup) │
        └───────────┘ └─────────┘ └───────────┘
```

### Phân loại tham số quan trọng

| Nhóm | Prefix | Ví dụ | Mô tả |
|------|--------|-------|-------|
| **Attitude PID** | `ATC_` | `ATC_RAT_RLL_P = 0.135` | Roll rate P gain |
| **Position** | `PSC_` | `PSC_POSZ_P = 1.0` | Position Z (altitude) P |
| **Navigation** | `WPNAV_` | `WPNAV_SPEED = 500` | Waypoint speed (cm/s) |
| **Failsafe** | `FS_` | `FS_THR_ENABLE = 1` | Throttle failsafe |
| **Battery** | `BATT_` | `BATT_CAPACITY = 2200` | Battery capacity (mAh) |
| **Serial** | `SERIAL` | `SERIAL2_PROTOCOL = 2` | TELEM2 = MAVLink2 |
| **EKF** | `EK3_` | `EK3_SRC1_POSXY = 3` | Position source = GPS |

### Truy cập tham số qua MAVLink

```python
# Đọc parameter
PARAM_REQUEST_READ (msg_id = 20)
    → target_system, target_component, param_id

# Ghi parameter  
PARAM_SET (msg_id = 23)
    → target_system, target_component, param_id, param_value, param_type

# Response
PARAM_VALUE (msg_id = 22)
    → param_id, param_value, param_type, param_count, param_index
```

Tổng số parameter: **~1500+** (ArduCopter 4.5+)

## 2.5 Luồng xử lý dữ liệu cảm biến

```
IMU Raw Data (ICM42688P @ 32kHz internal)
    │
    ├── Hardware FIFO → DMA Transfer → AP_InertialSensor
    │                                       │
    │                                  Low-pass Filter
    │                                  (Notch filter cho motor vibration)
    │                                       │
    │                              Bias Correction
    │                                       │
    │                              Temperature Compensation
    │                                       │
    └──────────────────────────────────┐    │
                                       │    │
                                  AP_AHRS (Attitude & Heading)
                                       │
                              ┌────────┴────────┐
                              │    NavEKF3       │
                              │ (Extended Kalman │
                              │    Filter v3)    │
                              │                  │
                              │ Inputs:          │
                              │ - IMU (accel+gyro)
                              │ - GPS (pos+vel)  │
                              │ - Baro (alt)     │
                              │ - Compass (yaw)  │
                              │ - Optical Flow   │
                              │ - Range Finder   │
                              │                  │
                              │ Outputs:         │
                              │ - Attitude (q)   │
                              │ - Position (NED) │
                              │ - Velocity (NED) │
                              │ - Sensor biases  │
                              └────────┬────────┘
                                       │
                              AC_AttitudeControl
                                       │
                              ┌────────┴────────┐
                              │  PID Controller  │
                              │                  │
                              │  Desired Rate    │
                              │       vs         │
                              │  Measured Rate   │
                              │       ↓          │
                              │  Motor Mixing    │
                              └────────┬────────┘
                                       │
                                  AP_Motors
                                       │
                              ┌────────┴────────┐
                              │  Motor Output    │
                              │  (DShot/PWM)     │
                              │                  │
                              │  M1  M2  M3  M4  │
                              └─────────────────┘
```

## 2.6 Flight Mode State Machine (ArduCopter)

```
                         ┌──────────────┐
                         │   STABILIZE  │ ← Default
                         │ (manual thr, │
                         │  auto level) │
                         └──────┬───────┘
                                │ Mode Switch
            ┌───────────────────┼───────────────────┐
            │                   │                   │
    ┌───────┴───────┐  ┌───────┴───────┐  ┌───────┴───────┐
    │   ALT_HOLD    │  │    LOITER     │  │    GUIDED     │
    │ (auto alt,    │  │ (auto alt +   │  │ (GCS/CC       │
    │  manual xy)   │  │  auto pos)    │  │  controlled)  │
    └───────────────┘  └───────┬───────┘  └───────┬───────┘
                               │                   │
                       ┌───────┴───────┐          │
                       │     AUTO      │←─────────┘
                       │ (waypoint     │  start_mission()
                       │  following)   │
                       └───────┬───────┘
                               │ mission complete
                       ┌───────┴───────┐
                       │     RTL       │
                       │ (return to    │
                       │  launch)      │
                       └───────┬───────┘
                               │ at home
                       ┌───────┴───────┐
                       │     LAND      │
                       │ (auto land    │
                       │  & disarm)    │
                       └───────────────┘
```

### Guided Mode (quan trọng cho Task 6-7)

Guided mode cho phép **companion computer** điều khiển drone qua MAVLink:

| MAVLink Message | Chức năng |
|----------------|-----------|
| `SET_POSITION_TARGET_GLOBAL_INT` | Bay tới tọa độ GPS |
| `SET_POSITION_TARGET_LOCAL_NED` | Di chuyển theo NED frame |
| `SET_ATTITUDE_TARGET` | Điều khiển attitude trực tiếp |
| `MAV_CMD_NAV_TAKEOFF` | Cất cánh |
| `MAV_CMD_NAV_LAND` | Hạ cánh |
| `MAV_CMD_DO_SET_MODE` | Đổi flight mode |

## 2.7 Cấu trúc thư mục mã nguồn

```
ardupilot/
├── ArduCopter/          # Copter vehicle code
│   ├── Copter.h/cpp     # Main class & setup/loop
│   ├── mode.h/cpp       # Flight mode base class
│   ├── mode_guided.cpp  # ★ Guided mode implementation
│   ├── mode_auto.cpp    # Auto (mission) mode
│   ├── motors.cpp       # Motor output logic
│   └── system.cpp       # System init
│
├── libraries/
│   ├── AP_HAL/          # Hardware abstraction
│   ├── AP_HAL_ChibiOS/  # STM32 implementation
│   ├── AP_InertialSensor/ # IMU driver
│   ├── AP_GPS/          # GPS driver
│   ├── AP_Compass/      # Magnetometer
│   ├── AP_Baro/         # Barometer
│   ├── AP_AHRS/         # Attitude estimation
│   ├── AP_NavEKF3/      # ★ EKF3 - core state estimator
│   ├── AC_AttitudeControl/ # ★ PID attitude controller
│   ├── AC_PosControl/   # Position controller
│   ├── AC_WPNav/        # Waypoint navigation
│   ├── AP_Motors/       # Motor mixing
│   ├── AP_Mission/      # Mission storage
│   ├── GCS_MAVLink/     # MAVLink communication
│   ├── AP_Param/        # Parameter system
│   ├── AP_Scheduler/    # Task scheduler
│   ├── AP_DroneCAN/     # ★ DroneCAN support (Task 4)
│   ├── AP_Periph/       # ★ Peripheral firmware (Task 5)
│   └── AP_SerialManager/ # Serial port management
│
├── Tools/
│   ├── autotest/        # Automated test scripts
│   ├── sim_vehicle.py   # SITL launcher
│   └── environment_install/ # Setup scripts
│
└── build/               # Build output
```
