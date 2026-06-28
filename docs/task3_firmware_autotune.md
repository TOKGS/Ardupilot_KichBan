# Task 3: Cài đặt Firmware & Auto-tune PID

## 3.1 Nạp Firmware ArduPilot

### Qua Mission Planner (Windows)

1. Tải Mission Planner: https://firmware.ardupilot.org/Tools/MissionPlanner/
2. Kết nối FC qua USB
3. **Setup** → **Install Firmware** → Chọn **ArduCopter** → Chọn board → Flash

### Qua QGroundControl (Cross-platform)

1. Tải QGC: https://docs.qgroundcontrol.com/master/en/getting_started/download_and_install.html
2. **Vehicle Setup** → **Firmware** → **ArduPilot** → **CopterFirmware**

## 3.2 Cấu hình ban đầu — Checklist

### Bước 1: Frame Type
```
Tham số: FRAME_CLASS = 1 (Quad)
         FRAME_TYPE = 1 (X layout)
```

### Bước 2: Calibration (theo thứ tự)

- [ ] **Accelerometer Calibration**
  - Mission Planner: Setup → Mandatory Hardware → Accel Calibration
  - Đặt drone theo 6 hướng (level, nose up, nose down, left, right, back)
  
- [ ] **Compass Calibration**
  - Setup → Mandatory Hardware → Compass
  - Xoay drone theo mọi hướng cho đến khi hoàn thành
  - Kiểm tra: `COMPASS_OFS_X/Y/Z` < 600 là tốt

- [ ] **Radio Calibration**
  - Setup → Mandatory Hardware → Radio Calibration
  - Di chuyển tất cả stick và switch đến giới hạn
  - Kiểm tra: Roll/Pitch/Yaw/Throttle channels đúng

- [ ] **ESC Calibration** (nếu dùng PWM, skip nếu DShot)
  - Setup → Mandatory Hardware → ESC Calibration
  
### Bước 3: Motor Test

```
Trong Mission Planner: Setup → Optional Hardware → Motor Test
- Test từng motor riêng lẻ (A, B, C, D)
- Kiểm tra chiều quay đúng:
  - Motor 1 (phải trước): CCW ↺
  - Motor 2 (trái trước): CW ↻  
  - Motor 3 (trái sau): CCW ↺
  - Motor 4 (phải sau): CW ↻
- Nếu sai chiều: đổi 2 dây motor bất kỳ hoặc đảo qua BLHeli
```

### Bước 4: Tham số cơ bản

```ini
# Serial configuration cho Companion Computer (Task 7)
SERIAL2_PROTOCOL = 2      # MAVLink2 trên TELEM2
SERIAL2_BAUD = 921        # 921600 baud

# GPS
GPS_TYPE = 1              # Auto-detect
GPS_GNSS_MODE = 0         # All constellations

# Battery
BATT_MONITOR = 4          # Analog voltage + current
BATT_CAPACITY = 2200      # mAh (thay theo pin thật)
BATT_VOLT_MULT = 10.1     # Voltage multiplier (calibrate!)
BATT_AMP_PERVLT = 17.0    # Current sensor (calibrate!)

# Safety
ARMING_CHECK = 1          # All pre-arm checks enabled
BRD_SAFETY_DEFLT = 0      # Disable safety switch (nếu không có)
```

## 3.3 First Hover Test

### Pre-flight Checklist

- [ ] Propellers đúng chiều (CW/CCW)
- [ ] Propellers siết chặt
- [ ] Battery đầy (>80%)
- [ ] GPS lock (>8 sats, HDOP < 2.0)
- [ ] Compass healthy
- [ ] Accelerometer calibrated
- [ ] RC failsafe configured
- [ ] Kill switch assigned

### Quy trình bay thử lần đầu

1. Đặt drone trên mặt phẳng, ngoài trời, hướng mũi về phía trước
2. Chế độ: **STABILIZE**
3. Arm: Throttle bottom-left 5 giây (hoặc arm switch)
4. Tăng throttle từ từ cho đến khi drone nhấc khỏi mặt đất
5. Hover ở ~1m trong 30 giây
6. Hạ cánh nhẹ nhàng
7. Disarm

> ⚠️ Nếu drone rung mạnh hoặc không ổn định → LAND NGAY → kiểm tra PID, motor balance, prop balance.

## 3.4 Auto-tune PID

### Điều kiện bay Auto-tune

- [ ] Đã bay thành công ở Stabilize mode
- [ ] Gió < 3 m/s (lặng gió)
- [ ] Battery > 50%
- [ ] Không gian trống > 10m mỗi hướng
- [ ] Altitude > 5m

### Quy trình

```
1. Bay lên 5-10m ở ALT_HOLD mode
2. Chuyển sang AUTOTUNE mode (qua RC switch hoặc GCS)
3. Drone sẽ tự thực hiện:
   - Roll oscillation → tìm Roll PID
   - Pitch oscillation → tìm Pitch PID  
   - Yaw oscillation → tìm Yaw PID
4. Mỗi trục mất ~2-5 phút
5. Khi hoàn thành → đèn LED thay đổi pattern
6. LAND ở AUTOTUNE mode (để save PID)
   ⚠️ Nếu chuyển mode trước khi land → PID KHÔNG được save!
```

### Tham số Auto-tune

```ini
AUTOTUNE_AXES = 7      # Tune all: Roll + Pitch + Yaw (bit mask: 1+2+4)
AUTOTUNE_AGGR = 0.1    # Aggressiveness (0.05-0.1 = conservative, safe)
AUTOTUNE_MIN_D = 0.001 # Minimum D gain
```

### Kết quả PID sau Auto-tune (ví dụ)

```ini
# Roll Rate PID
ATC_RAT_RLL_P = 0.135    # Proportional
ATC_RAT_RLL_I = 0.135    # Integral  
ATC_RAT_RLL_D = 0.0036   # Derivative
ATC_RAT_RLL_FF = 0        # Feedforward

# Pitch Rate PID (thường gần giống Roll)
ATC_RAT_PIT_P = 0.135
ATC_RAT_PIT_I = 0.135
ATC_RAT_PIT_D = 0.0036

# Yaw Rate PID
ATC_RAT_YAW_P = 0.18
ATC_RAT_YAW_I = 0.018
ATC_RAT_YAW_D = 0
ATC_RAT_YAW_FF = 0.015
```

> 💡 **Tip**: Chạy Auto-tune 2-3 lần để có kết quả tốt nhất. So sánh kết quả giữa các lần.

## 3.5 Kiểm tra sau Auto-tune

- [ ] Bay Stabilize: Drone giữ level tốt, phản hồi mượt
- [ ] Bay ALT_HOLD: Giữ độ cao ổn định
- [ ] Bay LOITER: Giữ vị trí GPS chính xác
- [ ] Bay Guided: Phản hồi command từ GCS
- [ ] Kiểm tra log: Không có DesRoll/DesPitch > 15° khi hover
- [ ] Vibration check: `VIBE.VibeX/Y/Z` < 30 m/s² 
