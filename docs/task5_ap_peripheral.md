# Task 5: Thiết kế cấu hình mạch và lập trình tích hợp cảm biến mới (AP_Peripheral)

## 5.1 Giới thiệu framework AP_Peripheral

**AP_Peripheral** là một firmware mã nguồn mở nằm trong hệ sinh thái ArduPilot, được thiết kế để biến các mạch vi điều khiển (như STM32) thành một node thông minh trên mạng DroneCAN.

Thay vì phải tự viết lại toàn bộ thư viện DroneCAN, quản lý hàng đợi (queue), và xử lý DSDL từ đầu, **AP_Peripheral cung cấp sẵn một bộ khung**:
- Tích hợp sẵn thư viện DroneCAN (libcanard).
- Kế thừa toàn bộ hệ thống driver cảm biến mạnh mẽ của ArduPilot (Baro, Compass, GPS, Lidar, v.v.).
- Tự động đóng gói và truyền/nhận dữ liệu với mạch FC trung tâm.

## 5.2 Ứng dụng với STM32

Trong đồ án này, bạn sử dụng **STM32 làm mạch xử lý ngoại vi (Peripheral Node)**. Quy trình tổng quan như sau:

```
[ Cảm biến mới ] --(I2C/SPI/UART)--> [ STM32 (AP_Peripheral) ] --(CAN Transceiver)--> [ Mạng DroneCAN ] --> [ FC Trung tâm ]
```

### Các mạch STM32 phổ biến hỗ trợ AP_Peripheral:
- STM32F103 (BluePill) - Board giá siêu rẻ, phù hợp làm node đơn giản.
- STM32F3 / F4 series (ví dụ: Matek L431 node).
- Các mạch phát triển STM32 Nucleo.

## 5.3 Cấu trúc mã nguồn AP_Peripheral

AP_Peripheral nằm tại đường dẫn: `ardupilot/Tools/AP_Peripheral/`.
Một firmware AP_Peripheral hoạt động tương tự như một vehicle (như Copter/Plane) nhưng chỉ xử lý cảm biến:

- `AP_Peripheral.cpp` / `.h`: Entry point, setup và loop.
- `hwdef.dat`: File định nghĩa phần cứng cực kỳ quan trọng, chỉ định chân nào của STM32 dùng cho I2C, UART, CAN.
- `Parameters.cpp`: Quản lý các cấu hình (có thể thay đổi thông số của node CAN ngay từ Mission Planner).

## 5.4 Quy trình tích hợp cảm biến mới

Giả sử bạn cần tích hợp một cảm biến mới (ví dụ: Cảm biến đo khoảng cách siêu âm hoặc đo chất lượng không khí), các bước thực hiện:

### Bước 1: Khai báo phần cứng (hwdef.dat) cho board STM32
Tạo cấu hình cho board STM32 của bạn trong `ardupilot/libraries/AP_HAL_ChibiOS/hwdef/Tên_Board_Của_Bạn/`.
Khai báo chân CAN, chân cắm cảm biến (UART/I2C/SPI).

```text
# Ví dụ hwdef cho STM32 node
MCU STM32F103xx
OSCILLATOR_HZ 8000000

# Khai báo CAN
PB8 CAN1_RX CAN1
PB9 CAN1_TX CAN1

# Khai báo I2C cho cảm biến
PB6 I2C1_SCL I2C1
PB7 I2C1_SDA I2C1
```

### Bước 2: Viết/Tái sử dụng Driver Cảm biến
Nếu cảm biến đã được ArduPilot hỗ trợ (trong `libraries/AP_RangeFinder` chẳng hạn), bạn chỉ cần bật nó lên.
Nếu là cảm biến hoàn toàn mới:
1. Viết class driver kế thừa từ class chuẩn của ArduPilot.
2. Đọc dữ liệu từ bus I2C/SPI.
3. Cập nhật dữ liệu vào state nội bộ.

### Bước 3: Đóng gói tin nhắn DroneCAN
Trong AP_Peripheral, các hàm update sẽ tự động lấy dữ liệu từ driver và đẩy xuống CAN bus.
- Nếu là GPS: đẩy ra `uavcan.equipment.ahrs.Fix`.
- Nếu là cảm biến khoảng cách: đẩy ra `uavcan.equipment.range_sensor.Measurement`.
- Nếu là dữ liệu custom đặc thù: Bạn cần định nghĩa DSDL mới hoặc dùng một message type dạng payload tự do (`uavcan.protocol.debug.KeyValue`).

## 5.5 Biên dịch và Nạp Firmware cho Node STM32

1. Sử dụng hệ thống build Waf của ArduPilot:
```bash
./waf configure --board=Tên_Board_Của_Bạn_Periph
./waf AP_Peripheral
```
2. Nạp file `.hex` hoặc `.bin` sinh ra vào mạch STM32 thông qua ST-Link hoặc bộ nạp UART/DFU.

## 5.6 Kết nối và Kiểm tra
Khi cắm STM32 node vào mạng CAN của FC trung tâm:
1. Dùng **Mission Planner**, mở tab **Setup -> Optional Hardware -> DroneCAN/UAVCAN**.
2. Nhấn "SLCan Mode CAN1".
3. Màn hình sẽ liệt kê Node STM32 của bạn đang online, hiển thị rõ phần mềm AP_Peripheral và bạn có thể update firmware, đổi tham số của node STM32 trực tiếp từ xa thông qua mạch FC.
