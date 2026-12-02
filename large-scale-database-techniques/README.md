# Xử lý bảng hàng tỷ dòng

1. Mở **Cam-nang-database.html** trong trình duyệt. Chọn Bài 1, chạy lệnh rồi đánh dấu bằng chứng ngay trong bài. Nút **Xuất checklist** tạo file Markdown có ghi chú của bạn. Nếu trình xem chỉ hiển thị bản tĩnh, mở file HTML đã tải trong trình duyệt hoặc dùng **Checklist.md**.
2. Mở Terminal trong thư mục chứa README này. Chạy `python3 labs/lab.py 1`. Đổi số cuối từ 1 đến 8 để học tuần tự. `python3 labs/lab.py all` tái tạo cả tám bài bằng thư viện chuẩn Python và SQLite có JSON1.
3. Ở bài 5, chạy `sh labs/mysql84.sh > mysql84-plan.txt` khi Docker đã sẵn sàng. Script chạy MySQL 8.4 trong container tạm và tự dọn sau khi hoàn tất. Bộ MySQL và RocksDB native chưa được chạy trong lần biên soạn. Các lab Python và các ca kiểm của bài tổng hợp đã chạy.
4. Đọc đề tổng hợp trước khi mở **doi-chieu/**. Chạy `python3 bai-tong-hop/case.py init case.sqlite` để tạo DB riêng của bạn. Thư mục **ket-qua/** có số đo của máy tham chiếu, bao gồm cả số liệu cho lời giải.
5. **Cam-nang.md** là bản nguồn có thể chỉnh sửa. **Checklist.md** là mẫu trống có thể dùng trong trình soạn thảo Markdown. Dữ liệu seed được sinh tại chỗ.
