# Lời giải tham khảo cho ca trực bán vé

## 1. Tách sự cố theo đường đọc và đường ghi

Đầu tiên xem trace của từng endpoint, chờ connection, thời gian SQL và cardinality của tenant. Nếu chậm do pool bị batch chiếm hết, việc thêm index cho một query chỉ giải quyết một phần. Với phone, giả thuyết là scan để trả quá ít dòng. Với feed, giả thuyết là thiếu chỉ mục phù hợp và thiếu tie-breaker. Với đối soát, câu hỏi là snapshot, throughput và cạnh tranh với OLTP. Kiểm tra ba giả thuyết ở cùng giờ cao điểm và so với mốc trước khi phát hành.

Một phương án tối thiểu trên bộ dữ liệu học tập nằm ở `doi-chieu/index.sql`. Áp dụng từng index riêng khi tìm hiệu ứng của từng thay đổi. File gộp dùng khi tái tạo phương án cuối. Chỉ chạy migration trên bản `case.sqlite` chưa có các index này.

```sh
sqlite3 case.sqlite < doi-chieu/index.sql
python3 bai-tong-hop/case.py check case.sqlite
python3 bai-tong-hop/case.py measure case.sqlite
python3 doi-chieu/failure.py case.sqlite
```

| Truy vấn | Phương án và plan quan sát | p95 trước → sau, ms |
|---|---|---|
| Phone + tenant | `(phone,tenant,id)`. SCAN → SEARCH covering theo hai điều kiện bằng. Phone đứng đầu còn phục vụ tra toàn cục trên một DB. | 4,234 → 0,006 |
| Feed | `(tenant,status,created DESC,id DESC)` và cursor hai thành phần. Plan đầu cần sort tạm, plan sau đi vào range của index. | 8,890 → 0,011 |
| Report tháng | `(status,created,amount)`. Với trạng thái cố định và khoảng ngày, engine cộng từ dải covering index. | 7,586 → 1,071 |

Đây là p95 của 21 lần query sau warm-up trên SQLite, một client, seed 180.000 đơn. Sáu ca so với oracle qua cả trước và sau. Ở SQLite, khóa chính INTEGER đã là rowid nên có thể thử bỏ hậu tố ID dư ở index phone để đo dung lượng. Bảng report chỉ có lợi khi tần suất và ngân sách đọc bù đủ chi phí duy trì index trên đường ghi. Có thể chấp nhận scan bản sao báo cáo rồi bỏ index này. Đổi quyết định khi phép đo A/B cho thấy write SLO bị ảnh hưởng.

## 2. Chứng minh tính đúng khi có ghi và retry

Script `failure.py` tạo bản sao trong RAM từ file nguồn để mô phỏng ba sự cố. Sau khi đọc trang 1, script chèn một đơn mới ở đầu danh sách. Trang 2 theo OFFSET lặp dòng cuối của trang trước. Cursor trả đúng nguyên 30 dòng mong đợi trong tình huống chèn này. Nếu thời gian sort hay status của dòng cũ thay đổi, cần nêu hợp đồng phân trang và yêu cầu snapshot với nghiệp vụ.

Lần thử đặt vé thứ hai dùng lại `(tenant,request_id)` sau tình huống mất ACK. Unique key chỉ cho phép một đơn trên mỗi key. Kiểm tra payload gốc để từ chối tái dùng key cho chuyến khác. Tenant khác được dùng cùng chuỗi request ID. Trong dịch vụ, lưu cả ID đơn/trạng thái trả về trong transaction để retry nhận lại cùng kết quả. Nếu thanh toán đi hệ thống ngoài, mang theo idempotency key phù hợp với nhà cung cấp và có bước reconcile.

Report chia range trên một bản sao bất biến và UPSERT subtotal theo bộ ba job/snapshot/chunk. Re-run chunk 0 vẫn cho bốn chunk và tổng 23.099.208 trên seed gốc. Đối với giao dịch bị đảo sau cutoff, chốt định nghĩa với tài chính: tạo bút toán đảo vào kỳ kế tiếp hoặc phát hành phiên bản báo cáo điều chỉnh có audit trail. `orders.status` hiện tại không đủ để tái tạo số lịch sử sau cập nhật; khi cần audit theo kỳ phải có lịch sử trạng thái hoặc sổ giao dịch append-only.

## 3. Quyết định partition và shard

Với 3 triệu đơn/ngày, 90 ngày nóng tương ứng khoảng 270 triệu đơn mới. Mỗi snapshot dung lượng cần ước lượng bằng **bytes thực mỗi đơn kể cả index**, nhân bản sao, headroom cho DDL/compaction và backup. 18 tháng nhu cầu đọc có thể tăng lên khoảng 1,64 tỷ đơn nếu tốc độ duy trì 547 ngày. Dự báo này cần hòa giải với con số 1,2 tỷ trong đề bằng tốc độ tăng theo thời gian và chính sách archive.

Giữ tra cứu nóng trên DB giao dịch. Thử partition theo tháng nếu retention mang lại lợi ích đo được, có archive/restore và thiết kế uniqueness hợp lệ. Đẩy bản sao snapshot/CDC sang kho phân tích nếu đối soát tranh CPU hoặc I/O. Doanh thu tháng cần chính xác, nên kiểm tra watermark/các sự kiện muộn trước khi đánh dấu kỳ hoàn tất.

Chỉ đề xuất sharding khi bản test cho thấy một writer vẫn bão hòa ở tải mục tiêu dù đã sửa query và cô lập report. Nếu có bốn shard theo tenant, 70% request có thể định tuyến một đích và 30% hỏi cả bốn. Trung bình **0,7 × 1 + 0,3 × 4 = 1,9 lượt truy cập shard trên mỗi lượt tra** khi chưa tính retry. Ở ví dụ 1.000 lượt tra mỗi giây, đó là 1.900 truy cập shard/giây; chỉ áp dụng phép nhân cho phần tải thuộc màn hình tra vé. Tenant chiếm 55% traffic vẫn có thể làm đầy một shard. Directory phone → tập shard hoặc tách tenant lớn là hai phương án cần đo cả QPS, độ trễ cập nhật và độ đầy đủ.

## 4. Rollout, tải và điểm dừng

1. Replay baseline ở tải cố định với phân bố tenant thực, tách lookup có/không có phone, cursor đầu/sâu, ghi đơn và báo cáo chạy đồng thời. Ghi req/s được nhận, req/s thành công, timeout và p95 mỗi route. Đặt 300 write/s, 1.000 read/s như đề, tăng dần đến mức đó. Xem CPU, IOPS, rows examined, pool wait, lock wait và replica lag cùng cửa sổ.
2. Rollout read path qua canary 1% → 10% → 50% → toàn bộ chỉ khi đủ mẫu cho tenant nóng. Ví dụ tiêu chí dừng của ca này: p95 tra vé trên 80 ms hoặc ghi trên 120 ms hai cửa sổ 5 phút liên tiếp, lỗi ≥ 0,1%, đối soát lệch bất kỳ hoặc replica lag quá ngân sách đã thỏa thuận. Quyết định ngưỡng lag từ yêu cầu đọc sau ghi.
3. Nếu mới đổi query, quay lui qua feature flag. Với read model, giữ đường đọc cũ đến khi đối soát xong. Với migration có di chuyển ghi, cần fence writer, replay delta và xác minh nguồn cũ đã bắt kịp trước khi đổi router trở lại. Xóa partition chỉ sau thử restore.
4. Số đo trong bộ lab đủ để chứng minh access path và một số invariant. p95 API ở tải 1.000 read/s, contention ở 300 write/s, failover nhiều máy và thời gian restore vẫn cần test riêng. Một phương án khác đạt các ràng buộc bằng bằng chứng tương đương cũng được điểm tối đa.
