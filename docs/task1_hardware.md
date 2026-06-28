# Task 1: Khảo sát hệ thống và cấu hình phần cứng cơ bản

## 1.1 Cấu trúc phần cứng Drone 4 cánh (Quadcopter)

### Nguyên lý hoạt động

Quadcopter sử dụng 4 động cơ brushless xoay theo 2 chiều đối nghịch (CW/CCW) để tạo lực nâng và điều khiển tư thế:

```
    Motor 1 (CCW)          Motor 2 (CW)
         ↺                      ↻
          \                    /
           \                  /
            +----- FC ------+
           /                  \
          /                    \
         ↻                      ↺
    Motor 4 (CW)           Motor 3 (CCW)
    
    Cấu hình X (phổ biến nhất)
```

| Chuyển động | Cơ chế |
|------------|--------|
| **Nâng/Hạ** (Throttle) | Tăng/giảm tốc độ cả 4 motor đồng đều |
| **Nghiêng trước/sau** (Pitch) | Tăng motor phía sau, giảm phía trước (hoặc ngược lại) |
| **Nghiêng trái/phải** (Roll) | Tăng motor bên phải, giảm bên trái (hoặc ngược lại) |
| **Xoay** (Yaw) | Tăng cặp CW, giảm cặp CCW (hoặc ngược lại) |

### Sơ đồ khối hệ thống

```
┌─────────────────────────────────────────────────────────────┐
│                    HỆ THỐNG DRONE QUADCOPTER                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              FLIGHT CONTROLLER (FC)                   │   │
│  │                                                       │   │
│  │  ┌─────────┐  ┌─────────┐  ┌──────────┐             │   │
│  │  │   MCU   │  │  Flash  │  │ Voltage  │             │   │
│  │  │(STM32H7)│  │ Storage │  │ Regulator│             │   │
│  │  └────┬────┘  └─────────┘  └──────────┘             │   │
│  │       │                                               │   │
│  │  ┌────┴────┐  ┌─────────┐  ┌──────────┐             │   │
│  │  │  IMU    │  │  Baro   │  │ OSD Chip │             │   │
│  │  │(ICM42688│  │(DPS310/ │  │(AT7456E) │             │   │
│  │  │ /BMI270)│  │ BMP388) │  │          │             │   │
│  │  └─────────┘  └─────────┘  └──────────┘             │   │
│  └──────────────────┬───────────────────────────────────┘   │
│                     │                                       │
│        ┌────────────┼────────────┐                          │
│        │            │            │                          │
│  ┌─────┴─────┐ ┌───┴───┐ ┌─────┴─────┐                   │
│  │  UART x4  │ │SPI/I2C│ │ PWM/DShot │                   │
│  │           │ │       │ │   x4-8    │                   │
│  └─────┬─────┘ └───┬───┘ └─────┬─────┘                   │
│        │           │           │                          │
│   ┌────┴────┐  ┌───┴───┐  ┌───┴────┐                     │
│   │GPS      │  │Compass│  │ESC 4in1│                     │
│   │RC Recv  │  │Lidar  │  │  │  │  │                     │
│   │Telemetry│  │Custom │  │ M1 M2 M3 M4                  │
│   │Comp. PC │  │Sensors│  │(Brushless Motors)              │
│   └─────────┘  └───────┘  └────────┘                     │
│                                                             │
│  ┌──────────────────┐  ┌──────────────────┐               │
│  │   POWER SYSTEM   │  │  COMMUNICATION   │               │
│  │                   │  │                   │               │
│  │ LiPo Battery     │  │ RC Receiver      │               │
│  │ Power Module     │  │ Telemetry Radio  │               │
│  │ (V & I sensing)  │  │ WiFi/4G (option) │               │
│  └──────────────────┘  └──────────────────┘               │
└─────────────────────────────────────────────────────────────┘
```

## 1.2 Các thành phần phần cứng chi tiết

### A. Flight Controller (FC) — Mạch điều khiển bay

FC là "bộ não" của drone, chạy firmware ArduPilot hoặc PX4.

| Tiêu chí | Entry Level | Mid Range | High End |
|----------|-------------|-----------|----------|
| **Board** | Matek H743-SLIM | Pixhawk 6C | Cube Orange+ |
| **MCU** | STM32H743 | STM32H753 | STM32H757 |
| **IMU** | ICM42688 (x1) | ICM42688 (x2) | ICM42688 (x3) |
| **Baro** | DPS310 | DPS310 x2 | MS5611 + DPS310 |
| **UART** | 4-6 | 6 | 6 |
| **CAN** | 0-1 | 2 | 2 |
| **Giá ~** | $30-50 | $100-150 | $250+ |

**Lưu ý**: Với đồ án cần UAVCAN (Task 4), board cần có **CAN port** → chọn từ mid-range trở lên.

### B. IMU (Inertial Measurement Unit)

IMU tích hợp trong FC, cung cấp dữ liệu gia tốc (accelerometer) và tốc độ góc (gyroscope).

| Chip | Tần số | Noise | Ghi chú |
|------|--------|-------|---------|
| **ICM42688P** | 32kHz | Thấp | Phổ biến nhất hiện nay |
| BMI270 | 6.4kHz | Trung bình | Bosch, rẻ hơn |
| MPU6000 | 8kHz | Cao | Cũ, không nên dùng |

ArduPilot đọc IMU ở fast loop (**400Hz** mặc định, có thể 800Hz trên H7).

### C. ESC (Electronic Speed Controller)

ESC nhận tín hiệu từ FC và điều khiển tốc độ motor brushless.

| Loại | Protocol | Tần số | Ưu/Nhược |
|------|----------|--------|----------|
| **PWM** | Analog | 50-490Hz | Cũ, độ trễ cao |
| **OneShot** | Analog | 1-8kHz | Tốt hơn PWM |
| **DShot** | Digital | 150-1200 | **Khuyến nghị** — digital, không cần calibrate |
| **BLHeli_32** | Firmware | — | ESC firmware phổ biến, hỗ trợ DShot600 |

**Khuyến nghị**: ESC 4-in-1 (tích hợp 4 ESC trên 1 board) + DShot600.

### D. GPS Module

| Module | Chip | Hệ thống | Compass | Ghi chú |
|--------|------|----------|---------|---------|
| BN-880 | uBlox M8N | GPS+GLONASS | HMC5883L | Budget |
| **Matek M10Q** | uBlox M10 | GPS+GAL+BDS | QMC5883L | **Khuyến nghị** |
| HERE3+ | uBlox M9N | Multi-GNSS | ICM20948 | High-end, CAN bus |

### E. RC Receiver

| Protocol | Tần số | Range | Latency | Ghi chú |
|----------|--------|-------|---------|---------|
| **ELRS** | 2.4GHz/900MHz | 10-100km | <5ms | **Khuyến nghị** — open source |
| CRSF (TBS) | 2.4GHz/900MHz | 10-50km | <5ms | Commercial |
| FrSky (ACCST) | 2.4GHz | 1-3km | ~18ms | Legacy |
| SBUS | — | — | ~7ms | Output protocol (RC→FC) |

## 1.3 Sơ đồ đấu nối chi tiết

### Chuẩn kết nối (với Pixhawk-type FC)

```
                    ┌──────────────────────┐
                    │   FLIGHT CONTROLLER   │
                    │                       │
    RC Receiver ────┤ UART1/RC  (SBUS/CRSF)│
                    │                       │
    GPS Module ─────┤ GPS Port  (UART+I2C) │──── GPS TX/RX + Compass SDA/SCL
                    │                       │
    Telemetry ──────┤ TELEM1    (UART)     │──── SiK Radio 57600 baud
                    │                       │
    Companion PC ───┤ TELEM2    (UART)     │──── RPi UART 921600 baud
                    │                       │
    CAN Sensor ─────┤ CAN1      (CANL/CANH)│──── DroneCAN bus (Task 4-5)
                    │                       │
    ESC 4-in-1 ─────┤ MOTOR 1-4 (DShot600) │
                    │                       │
    Power Module ───┤ POWER     (V+I sense)│──── Battery voltage & current
                    │                       │
    Buzzer ─────────┤ BUZZER               │
                    └──────────────────────┘
```

### Bảng pin-out chi tiết

| Kết nối | FC Port | Protocol | Baud/Freq | Dây |
|---------|---------|----------|-----------|-----|
| RC Receiver → FC | UART1/SBUS | CRSF/SBUS | 420kbaud | TX, RX, 5V, GND |
| GPS → FC | GPS | UART + I2C | 38400 | TX, RX, SDA, SCL, 5V, GND |
| Compass → FC | I2C (qua GPS port) | I2C | — | SDA, SCL |
| ESC → FC | Motor outputs | DShot600 | 600kbps | Signal (x4), GND |
| ESC → Battery | Direct | Power | — | Battery +, Battery − |
| ESC → Motors | 3-phase | BLDC | — | 3 dây mỗi motor (A, B, C) |
| Power Module → FC | Power | Analog | — | VBAT, CURR, 5V, GND |
| Telemetry → FC | TELEM1 | MAVLink | 57600 | TX, RX, 5V, GND |
| Companion PC → FC | TELEM2 | MAVLink | 921600 | TX, RX, GND |
| CAN Sensor → FC | CAN1 | DroneCAN | 1Mbps | CANH, CANL, 5V, GND |

## 1.4 Checklist linh kiện (đề xuất cho đồ án)

- [ ] Flight Controller (có CAN port): Pixhawk 6C / Matek H743-WING
- [ ] ESC 4-in-1: 35-50A BLHeli_32 / AM32
- [ ] Motors x4: 2306 1700KV (6S) hoặc 2400KV (4S)
- [ ] Propellers x8 (spare): 5" hoặc 7" tùy frame
- [ ] Frame: S500 / F450 / custom
- [ ] GPS: Matek M10Q hoặc HERE3+
- [ ] RC Transmitter + Receiver: RadioMaster + ELRS
- [ ] Battery: 4S/6S 1300-2200mAh LiPo
- [ ] Power Module: Matek PM06 v2
- [ ] Telemetry Radio pair: SiK 433/915MHz
- [ ] Companion Computer: Raspberry Pi 4/5
- [ ] CAN transceiver (cho Task 5): MCP2551 hoặc tích hợp trên FC
- [ ] Dây tín hiệu, connector JST/XT, heat shrink, v.v.

## 1.5 An toàn khi thao tác phần cứng

> ⚠️ **QUAN TRỌNG — An toàn trước khi cấp nguồn:**

1. **LUÔN** tháo cánh quạt khi test trên bàn
2. Kiểm tra **cực tính** battery connector trước khi cắm
3. Kiểm tra **motor spin direction** trước khi bay (1&3 CCW, 2&4 CW)
4. Set **arm switch** trên RC — không để drone tự arm
5. Có **kill switch** trên RC channel
6. Test ESC calibration với cánh quạt đã tháo
