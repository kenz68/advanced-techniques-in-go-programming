# Checklist thực hành xử lý database

Đánh dấu sau khi tự chạy và lưu bằng chứng. Mỗi bài có ba ô. Tiến độ kỹ thuật = số bài 1–8 đủ 3 ô / 8. Bài tổng hợp chấm riêng. Điểm xuất phát của người học là 0/8. Bản HTML có bộ đếm tự động và nút xuất tiến độ.

| Bài | Ngày | Số mục đạt / 3 | Bằng chứng / file log |
|---|---|---:|---|
| 1. Baseline và scan | | 0 | |
| 2. B-tree và chi phí ghi | | 0 | |
| 3. Index ghép và cursor | | 0 | |
| 4. Mô hình đọc cho follow | | 0 | |
| 5. Partition và retention | | 0 | |
| 6. Shard key và fan-out | | 0 | |
| 7. Batch scan song song | | 0 | |
| 8. LSM và compaction | | 0 | |
| Tổng hợp. Bài toán tổng hợp | | 0 | |

## 1. Baseline và scan

- [ ] Lưu hai plan và COUNT/SUM đúng trên seed 180.000 dòng.
- [ ] Thử thêm một kích thước, ghi số dòng khớp và p95 ở cả hai lần.
- [ ] Quyết định truy vấn nào cần giảm lượng dữ liệu đọc, giải thích bằng tỷ lệ chọn lọc.

Dự đoán → kết quả quan sát → điều chỉnh quyết định: …

Bằng chứng (lệnh, phiên bản, plan, kết quả, đường dẫn): …

## 2. B-tree và chi phí ghi

- [ ] Xác minh trả cùng 5 ID và trường hợp không có kết quả.
- [ ] Ghi plan trước/sau, p95 lookup, dung lượng tăng và thời gian ghi 2.000 dòng.
- [ ] Giải thích plan tìm theo hậu tố, đề xuất cách rollout và thu hồi index.

Dự đoán → kết quả quan sát → điều chỉnh quyết định: …

Bằng chứng (lệnh, phiên bản, plan, kết quả, đường dẫn): …

## 3. Index ghép và cursor

- [ ] Lưu plan ở ba trạng thái và xác nhận thứ tự 30 ID giống nhau.
- [ ] Ghi p95 OFFSET/cursor ở trang sâu, giải thích vai trò khóa phụ ID.
- [ ] Nêu hành vi khi insert mới, đổi sort key và yêu cầu nhảy trang.

Dự đoán → kết quả quan sát → điều chỉnh quyết định: …

Bằng chứng (lệnh, phiên bản, plan, kết quả, đường dẫn): …

## 4. Mô hình đọc cho follow

- [ ] So sánh membership của mảng 10.000 phần tử với bảng cạnh.
- [ ] Ghi độ lệch counter khi worker dừng, rồi kiểm tra crash/replay/unfollow.
- [ ] Chọn nguồn chuẩn, độ trễ cho phép và cách rebuild không đếm hai lần.

Dự đoán → kết quả quan sát → điều chỉnh quyết định: …

Bằng chứng (lệnh, phiên bản, plan, kết quả, đường dẫn): …

## 5. Partition và retention

- [ ] Chạy mô phỏng và đối chiếu COUNT/SUM giữa bảng phẳng và tháng 3.
- [ ] Chạy MySQL native, lưu cột partitions của hai truy vấn và retention_ok=1.
- [ ] So với bảng có index thời gian, nêu ảnh hưởng lên unique key, dữ liệu muộn và restore.

Dự đoán → kết quả quan sát → điều chỉnh quyết định: …

Bằng chứng (lệnh, phiên bản, plan, kết quả, đường dẫn): …

## 6. Shard key và fan-out

- [ ] Ghi kích thước bốn shard, tỷ lệ shard lớn nhất và số đích trên mỗi truy vấn.
- [ ] Tái hiện bỏ shard 1 và giải thích cách API báo dữ liệu chưa đầy đủ.
- [ ] Chọn shard key, nêu rủi ro hot tenant và quy trình chuyển quyền ghi.

Dự đoán → kết quả quan sát → điều chỉnh quyết định: …

Bằng chứng (lệnh, phiên bản, plan, kết quả, đường dẫn): …

## 7. Batch scan song song

- [ ] Đối chiếu COUNT/SUM của một scan, bốn chunk nối tiếp và song song.
- [ ] Ghi p50/p95 của ba phương án và giả thuyết về I/O hoặc CPU.
- [ ] Giải thích snapshot và chứng minh chạy lại chunk không nhân đôi subtotal.

Dự đoán → kết quả quan sát → điều chỉnh quyết định: …

Bằng chứng (lệnh, phiên bản, plan, kết quả, đường dẫn): …

## 8. LSM và compaction

- [ ] Ghi số lần dò cùng bộ absent key với và không có Bloom.
- [ ] Đối chiếu giá trị mới nhất và key đã xóa trước/sau full merge.
- [ ] Phân biệt số dò logic với I/O vật lý, đề xuất metric đo trên RocksDB thật.

Dự đoán → kết quả quan sát → điều chỉnh quyết định: …

Bằng chứng (lệnh, phiên bản, plan, kết quả, đường dẫn): …

## Cuối khóa. Bài toán tổng hợp

- [ ] Lưu giả thuyết, phương án và số đo trước khi xem đáp án.
- [ ] Chạy sáu ca kiểm tra, bổ sung ca chèn giữa hai trang và retry, lưu kết quả.
- [ ] Nộp bảng quyết định, kế hoạch tải/rollback, tự chấm theo rubric và ghi mục cần thử lại.

Dự đoán → kết quả quan sát → điều chỉnh quyết định: …

Bằng chứng (lệnh, phiên bản, plan, kết quả, đường dẫn): …

## Theo dõi sau khóa học

- [ ] Thử db_bench trên RocksDB và lưu log build/read của hai cấu hình.
- [ ] Chạy lại bài yếu nhất sau một tuần bằng một workload khác.
- [ ] Chọn một phép thử production-like từ mục Hướng nghiên cứu và ghi tiêu chí đạt trước khi chạy.

Tự chấm bài tổng hợp: tính đúng __/2 · cách đo __/2 · chọn kỹ thuật __/2 · xử lý lỗi __/2 · rollout __/2. Tổng __/10.
