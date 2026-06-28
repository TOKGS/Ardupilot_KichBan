Khảo sát hệ thống và cấu hình phần cứng cơ bản: Nghiên cứu cấu trúc phần cứng của cấu hình drone 4 cánh ,thực hiện đấu nối mạch điều khiển bay với các ngoại vi tiêu chuẩn (IMU, ESC, Động cơ, GPS, RC Receiver).

2. Nghiên cứu cấu trúc mã nguồn mở ArduPilot/PX4: Phân tích kiến trúc phần mềm, cơ chế quản lý luồng thời gian thực, hệ thống quản lý tham số và luồng xử lý dữ liệu cảm biến/điều khiển của nền tảng.

3. Cài đặt hệ thống và Cân chỉnh động học (Vận hành & Auto-tune): Triển khai nạp firmware mã nguồn mở, thiết lập các tham số cấu hình ban đầu, thực hiện quy trình Auto-tune trong điều kiện bay thực tế để tối ưu hóa bộ tham số PID nhằm đạt độ ổn định tư thế cao nhất.

4. Nghiên cứu giao thức truyền thông nội bộ (AP_Peripheral / UAVCAN): Tìm hiểu framework AP_Peripheral của ArduPilot hoặc tương đương trên PX4, tập trung vào giao thức mạng nội bộ UAVCAN/CAN bus để chuẩn bị cho việc mở rộng phần cứng.

5. Thiết kế cấu hình mạch và lập trình tích hợp cảm biến mới: Lập trình tùy biến phần sụn để mạch hỗ trợ đọc dữ liệu từ các dòng cảm biến mới và đóng gói dữ liệu truyền về mạch điều khiển chính thông qua mạng CAN.

6. Nghiên cứu cơ chế điều khiển ngoại vi : Khai thác cấu trúc tập lệnh MAVLink và chế độ bay Guided trên phần mềm điều khiển bay, thiết lập cấu hình cho phép nhận tập lệnh điều khiển từ thiết bị ekíp ngoài.

7. Tích hợp hệ thống máy tính đồng hành :Thực hiện kết nối vật lý và cấu hình phần mềm giao tiếp thời gian thực giữa mạch điều khiển bay và máy tính nhúng phụ trợ để truyền nhận dữ liệu trạng thái và tập lệnh bay.

8. Phát triển và thử nghiệm kịch bản bay mô phỏng : Triển khai kiểm thử tập lệnh điều khiển từ Companion Computer sang mạch điều khiển thông qua môi trường mô phỏng Software-in-the-Loop hoặc Hardware-in-the-Loop để đảm bảo an toàn thuật toán.

9. Thử nghiệm thực tế và thiết lập cơ chế an toàn : Tiến hành bay thử nghiệm thực tế với mô hình khung 4 cánh theo các quỹ đạo điều khiển từ máy tính đồng hành; cấu hình các lớp bảo vệ an toàn như tự động hạ cánh hoặc trả quyền điều khiển về Remote khi mất kết nối.

10. Đánh giá hiệu năng và tổng kết báo cáo: Đo lường các chỉ số về độ trễ đáp ứng tập lệnh, độ chính xác bám quỹ đạo được chỉ định từ Companion Computer và đóng gói thành báo cáo kỹ thuật hoàn chỉnh.