# Xử lý bảng hàng tỷ dòng

Từ một API tìm vé chậm đến quyết định chia dữ liệu qua nhiều máy. Tám bài thực hành dành cho kỹ sư backend, có dữ liệu tái tạo được, kết quả đối chứng và một buổi xử lý sự cố cuối khóa.

## Đọc lại bài gốc

Hãy đặt mình vào ca trực của dịch vụ bán vé. Sau khi thêm tìm kiếm theo số điện thoại, khách phải đợi dù kết quả chỉ có năm đơn. Cùng lúc, bộ phận đối soát đọc gần hết bảng để chốt doanh thu. Cả hai câu SQL có thể hiện chữ “scan”. Với API, câu hỏi là vì sao phải duyệt nhiều dữ liệu để tìm năm đơn. Với đối soát, câu hỏi là bao lâu thì đọc xong tập dữ liệu bắt buộc, có làm chậm đặt vé và có đếm tiền hai lần khi job chạy lại không.

Bài gốc *Esri award-winning Solution Architect chia sẻ về cách xử lý với Database hàng tỷ Rows* đã nêu đúng các lựa chọn lớn. Bảng dưới ghi rõ những chỗ cần đào sâu trước khi áp dụng vào hệ thống thật.

| Ý trong bài gốc | Điểm cần làm rõ | Cách kiểm tra trong cẩm nang |
|---|---|---|
| Full scan trên bảng lớn có chi phí cao | Scan có thể đọc từ cache. Đọc vài dòng kết quả và tổng hợp 86% bảng có mục tiêu khác nhau. | Bài 1 và 7. Đối chiếu kết quả, tỷ lệ chọn lọc và thời gian hoàn tất. |
| Tạo index cho email, ngày, hoặc cột tìm kiếm | Cùng một index có thể được quét toàn bộ hoặc được dùng để tìm một khoảng hẹp. Thứ tự cột, thứ tự sort và chi phí ghi quyết định giá trị. | Bài 2–3. So sánh lookup, hậu tố và hai kiểu phân trang. |
| B-tree và LSM giúp truy xuất dữ liệu | B-tree của một access path và kiến trúc ghi LSM là hai quyết định ở các tầng khác nhau. Compaction dùng lại phần I/O vừa tiết kiệm ở đường ghi. | Bài 2 và 8. Đếm lượt dò run, dữ liệu hợp nhất và thử thêm trên RocksDB. |
| Partition theo tháng giúp loại bỏ phần dữ liệu thừa | Query cần điều kiện suy ra được từ partition key. PK/UNIQUE và cách xóa dữ liệu cũ ảnh hưởng thiết kế. | Bài 5. Xem tên partition do MySQL chọn, so với bảng phẳng có index. |
| Shard theo user để phân tải | Số dòng, QPS và số byte của từng shard có thể lệch theo ba cách khác nhau. Tra theo email/điện thoại có thể phải hỏi toàn cụm. | Bài 6. Đếm đích truy cập và chủ động bỏ một shard để thấy kết quả thiếu. |
| Nhúng danh sách following trong profile | Lấy tất cả following, kiểm tra membership, tìm followers ngược và đếm followers là bốn yêu cầu khác nhau. | Bài 4. So sánh JSON với bảng cạnh, sau đó ngắt worker và phát lại sự kiện. |

## Chuẩn bị và cách học

Giải nén bộ thực hành. Mở Terminal ở thư mục chứa `labs/` và `bai-tong-hop/`. Bộ chính dùng Python 3.9+ và SQLite có JSON1. macOS/Linux chạy các lệnh dưới đây. Windows có thể dùng WSL hoặc đổi `python3` thành `py` cho các bài Python. Riêng phần partition native dùng Docker đang chạy và image MySQL 8.4. Phần kiểm tra LSM trên engine thật dùng `db_bench` của RocksDB.

```sh
python3 --version
python3 -c "import sqlite3; c=sqlite3.connect(':memory:'); print(sqlite3.sqlite_version, c.execute('select json_valid(?)', ('[]',)).fetchone())"
python3 labs/lab.py 1
```

Mỗi lần chạy `lab.py` tạo dữ liệu mới, tự kiểm tra kết quả và dọn thư mục tạm. Bài tổng hợp giữ lại file DB để bạn tự sửa. Học từ 1 đến 8. Sau mỗi bài, lưu plan, phép đo và quyết định vào checklist. Khi đủ ba mục, chuyển sang bài kế. Thời lượng bên dưới là ước tính cho một lượt chạy, đọc plan và viết kết luận.

| Bài | Câu hỏi phải trả lời | Thời lượng |
|---|---|---|
| 1 | Scan đang lãng phí công việc ở đâu? | 30 phút |
| 2 | Một index mua được bao nhiêu tốc độ đọc, đổi bao nhiêu chi phí ghi? | 45 phút |
| 3 | Vì sao trang sâu vẫn chậm sau khi đã thêm index? | 45 phút |
| 4 | Thay đổi mô hình đọc có giữ được đúng số follower sau retry? | 60 phút |
| 5 | Query thật sự đọc mấy partition và việc lưu trữ cũ có dễ hơn? | 60 phút |
| 6 | Shard key đưa request về một nơi hay phát tán khắp cụm? | 45 phút |
| 7 | Thêm worker có rút ngắn batch mà vẫn đối soát đúng? | 45 phút |
| 8 | Bloom filter và compaction chuyển chi phí giữa đọc và ghi ra sao? | 45 phút |

### Quy ước đo

Dữ liệu gồm 180.000 đơn từ tháng 1 đến tháng 4/2026. Đơn vị tiền là số nguyên. Khoảng một nửa số đơn thuộc tenant 1. Cứ bảy đơn có một đơn hủy. Ngày lặp lại có chủ đích để làm lộ lỗi cursor thiếu khóa phụ. Số điện thoại lưu dưới dạng chuỗi để giữ số 0 đầu tiên. Dữ liệu mẫu chỉ dùng 28 ngày đầu mỗi tháng. Mốc nghiệp vụ trong lab dùng UTC.

- **Chốt tính đúng trước.** Đối chiếu ID, thứ tự, COUNT và SUM theo từng bài. Hãy thử cả giá trị tồn tại lẫn giá trị vắng mặt. Một query bỏ mất khách có thể nhanh bất thường.
- **Chỉ đổi một yếu tố.** Giữ cùng dữ liệu, tham số, phiên bản và máy. Mỗi query được làm nóng một lần rồi lấy nhiều mẫu bằng đồng hồ đơn điệu. p50 là trung vị. p95 lấy mẫu ở hạng `ceil(0,95 × n)`. Với 21 lần chạy, đó là mẫu thứ 20. Kết quả ghi đơn vị ms. Thời gian seed nằm ngoài phép đo.
- **Phân biệt ba lớp số liệu.** `EXPLAIN QUERY PLAN` của SQLite mô tả access path. `EXPLAIN ANALYZE` của MySQL thực thi SELECT và báo số liệu theo iterator. Latency end-to-end của API còn bao gồm chờ trong connection pool, mạng, đọc kết quả và mã ứng dụng. Trong MySQL, đọc node con trước, xem `actual rows × loops` để ước lượng số dòng iterator phát ra, xem cả số dòng bị lọc ở node cha. Thời gian node cha thường gồm công việc node con, cộng tất cả sẽ đếm lặp.
- **Ghi điều kiện bất lợi.** Thử thêm tenant nóng/lạnh, ngày cao điểm, page sâu, số điện thoại không tồn tại. Số đo một client trên laptop có thể dùng để giải thích cơ chế. Để xét SLO, replay phân bố tham số và tỷ lệ đọc/ghi đại diện, ghi throughput và p95/p99 theo cửa sổ. So sánh cùng mức tải yêu cầu, theo dõi cả lỗi và số request đã hoàn tất.
- **Sổ đo mẫu.** Điền `engine/version | dataset | query+tham số | concurrency | cache | số mẫu | plan | kết quả đúng | p50/p95 | tác dụng phụ | quyết định`. Phép đo ghi của bài 2 gồm rollback, số đo batch của bài 7 dùng 11 mẫu. Chúng trả lời các câu hỏi riêng.

Tài liệu tra cứu về [plan SQLite](https://www.sqlite.org/eqp.html) và [EXPLAIN của MySQL](https://dev.mysql.com/doc/refman/8.4/en/explain.html).

## Bài 1. Đọc execution plan và thiết lập baseline

**Sự cố.** CSKH tra một thuê bao. Phép lọc trả chưa đến một phần vạn bảng. Job đối soát cũng scan nhưng chỉ được hoàn tất nếu cộng mọi đơn đã trả tiền. Hãy viết trước dự đoán của bạn về số bản ghi khớp và lý do hai truy vấn có deadline khác nhau.

```sh
python3 labs/lab.py 1
python3 labs/lab.py 1 --rows 360000
```

```sql
-- SQLite. Chạy tự động trong bài 1.
EXPLAIN QUERY PLAN
SELECT id FROM orders WHERE phone='0900000042' ORDER BY id;

SELECT COUNT(*), SUM(amount)
FROM orders WHERE status='paid';
```

Trên seed mặc định, lookup trả 5/180.000 dòng, khoảng 0,0028%. Report sử dụng 154.286 dòng, tổng 92.494.315. Cả hai plan đều là `SCAN orders`. Chênh lệch nằm ở lượng dữ liệu có ích cho từng người gọi. Nếu schema là `users(id,email)` của ví dụ gốc, cùng phép thử là `SELECT id FROM users WHERE email=?`. Nếu email phải duy nhất theo tenant, hãy kiểm tra và ràng buộc đúng cặp `(tenant_id,email)`.

**Cách đọc bằng chứng.** Khi nhân đôi seed với cùng công thức, số lần xuất hiện của điện thoại cũng có thể tăng. Ghi cả số kết quả. Một đường tăng latency theo kích thước bảng củng cố giả thuyết về chi phí scan. Nếu bảng nằm trong RAM, chi phí có thể chủ yếu là CPU và băng thông bộ nhớ. Ở production, đối chiếu tỷ lệ cache miss, storage latency và CPU trong đúng cửa sổ truy vấn, rồi mới quy nguyên nhân cho đĩa.

**Quyết định.** Dùng lookup làm ứng viên cho bài 2. Với report, giữ bản scan làm kết quả chuẩn cho bài 7. Hoàn thành khi giải thích được vì sao một full scan đáng sửa còn full scan kia có thể được giữ.

## Bài 2. Thiết kế B-tree cho truy vấn tra cứu

**Sự cố.** Sau khi thêm tìm khách theo số điện thoại, dịch vụ chậm dù truy vấn theo khóa chính vẫn nhanh. Điện thoại có thể xuất hiện trong nhiều đơn. Đặt `UNIQUE(phone)` sẽ thay đổi nghiệp vụ.

```sh
python3 labs/lab.py 2
```

```sql
CREATE INDEX ix_phone ON orders(phone);
-- SQLite dùng ANALYZE. MySQL dùng ANALYZE TABLE orders.
ANALYZE;
EXPLAIN QUERY PLAN
SELECT id FROM orders WHERE phone='0900000042' ORDER BY id;
EXPLAIN QUERY PLAN
SELECT id FROM orders WHERE substr(phone,-4)='0042';
```

B-tree giữ key theo thứ tự. Với phép bằng, engine có thể tìm đầu dải số điện thoại và đọc các entry liền nhau. Trong lab, `id INTEGER PRIMARY KEY` là rowid của SQLite nên secondary index đã đủ trả về ID. Với InnoDB, secondary index chứa cột khóa chính. Lấy thêm `amount` có thể phải đọc tiếp bản ghi theo PK. Trước khi thêm `amount` vào index để bao phủ query, hãy đo số lượt đọc giảm và kích thước index tăng.

**Kết quả đã chạy.** Plan đổi từ `SCAN orders` sang `SEARCH ... USING COVERING INDEX ix_phone (phone=?)`; vẫn trả cùng 5 ID. p95 3,555 → 0,006 ms. File DB tăng 3.411.968 byte, gồm cả trang thống kê. Ghi 2.000 dòng vào một transaction rồi rollback có p50 0,897 → 1,861 ms. Chi phí commit bền vững và cạnh tranh giữa writer cần phép thử riêng. Truy vấn hậu tố hiện `SCAN ... USING COVERING INDEX`: engine vẫn phải duyệt index vì hậu tố không tạo được một khoảng hẹp từ đầu khóa.

**Đưa vào dịch vụ.** Chuẩn hóa số điện thoại nhất quán lúc ghi và lúc tìm. Nếu nhập theo quốc gia, xác định quy tắc với nghiệp vụ trước khi backfill. Hậu tố bốn chữ số có độ chọn lọc thấp và thường cần thêm phạm vi tenant. Với InnoDB, thử `ALTER TABLE orders ADD INDEX ix_phone(phone), ALGORITHM=INPLACE, LOCK=NONE;` trên bản sao đại diện, theo dõi metadata lock lúc bắt đầu/kết thúc, dung lượng tạm, write latency và lag replica. Đặt ngưỡng quay lui theo SLO của dịch vụ. Khi cần đánh giá tác động bỏ index đã triển khai, MySQL cho thử `ALTER TABLE orders ALTER INDEX ix_phone INVISIBLE;` rồi `VISIBLE`; index vô hình vẫn tốn chi phí cập nhật. Chỉ xóa khi đã xác nhận các workload khác.

Tài liệu về [secondary index của InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-index-types.html) và [chi phí online DDL](https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl-performance.html).

## Bài 3. Composite index và phân trang theo cursor

**Sự cố.** Màn hình lịch sử đơn của tenant lớn trả nhanh ở trang đầu, chậm ở trang thứ 668. Hai vấn đề có thể cùng tồn tại: phải sort nhiều dòng và phải bỏ qua 20.000 kết quả đã tìm được.

```sh
python3 labs/lab.py 3
```

```sql
CREATE INDEX ix_feed ON orders(tenant,status,created DESC,id DESC);

SELECT id,created FROM orders WHERE tenant=1 AND status='paid'
ORDER BY created DESC,id DESC LIMIT 30 OFFSET 20000;

-- Bind ngày và ID cuối trang trước. Cả hai cột đều NOT NULL trong thiết kế thật.
SELECT id,created FROM orders WHERE tenant=? AND status='paid'
  AND (created,id)<(?,?)
ORDER BY created DESC,id DESC LIMIT 30;
```

Hai điều kiện bằng thu hẹp miền tìm kiếm. Trong miền đó, index đã có thứ tự cần trả. `id` giúp xác định thứ tự giữa các đơn cùng ngày. Bỏ `id` khỏi cursor có thể nhảy qua toàn bộ phần còn lại của một ngày. Đổi UI sang sort theo số tiền là một query pattern mới. Endpoint truy vấn mọi trạng thái cũng cần xem lại thứ tự cột vì `status` đứng trước `created`. Index có thể giúp lọc một phần mà engine vẫn phải sort.

**Thử ba trạng thái của cùng trang.** Không index: plan có `USE TEMP B-TREE FOR ORDER BY`, p95 27,752 ms. Có index nhưng dùng OFFSET: p95 0,317 ms. Cùng index và cursor đã biết: p95 0,065 ms. Script đối chiếu đủ 30 ID theo đúng thứ tự. Bước lấy cursor bằng OFFSET chỉ dùng để tìm đúng biên trong thí nghiệm. Trong API, client gửi lại cursor của trang trước. MySQL kèm biến thể `created < ? OR (created = ? AND id < ?)` để bạn xem range thực sự qua `EXPLAIN ANALYZE`.

**Tình huống thay đổi dữ liệu.** Nếu thêm đơn mới hơn sau khi đọc trang 1, OFFSET có thể lặp dòng. Cursor ổn định hơn với khóa sort bất biến. Nếu đơn đổi trạng thái, bị xóa hoặc `created` bị sửa, kết quả giữa hai request vẫn có thể đổi. Muốn xuất toàn bộ tập tại một thời điểm phải thiết kế snapshot hoặc watermark với quy tắc cho cập nhật/xóa. Token cursor nên gắn với tenant, bộ lọc và thứ tự. Vẫn kiểm tra quyền tenant tại server. Ghi vào checklist cách API xử lý nhu cầu “nhảy tới trang 1.000”.

Tài liệu về [thứ tự cột trong index MySQL](https://dev.mysql.com/doc/refman/8.4/en/multiple-column-indexes.html).

## Bài 4. Đổi mô hình dữ liệu cho quan hệ follow

**Tình huống.** Đọc profile có ba thao tác nóng: Alice đã follow Bob chưa, ai đang follow Bob, và Bob có bao nhiêu follower. Một profile nhỏ được đọc trọn vẹn có thể phù hợp với mảng JSON. Khi số quan hệ tăng, hãy xem từng thao tác đọc và cả lần ghi đồng thời vào cùng profile.

```sh
python3 labs/lab.py 4
```

```sql
CREATE TABLE follows(follower INTEGER, target INTEGER, PRIMARY KEY(follower,target));
CREATE INDEX ix_target ON follows(target,follower);
SELECT EXISTS(SELECT 1 FROM follows WHERE follower=? AND target=?);
SELECT follower FROM follows WHERE target=? AND follower>? ORDER BY follower LIMIT 50;
SELECT COUNT(*) FROM follows WHERE target=?;
-- SQLite JSON1: tìm membership trong profile đã định danh.
SELECT EXISTS(SELECT 1 FROM profile,json_each(profile.following) j
              WHERE profile.id=? AND j.value=?);
```

**Thí nghiệm A.** Tìm phần tử cuối trong mảng 10.000 following và tìm cùng cạnh theo PK. p95 lần lượt 0,303 và 0,0012 ms. Thử cả ID vắng mặt. Phép đo này trả lời membership trên representation cụ thể của SQLite. Nếu ứng dụng luôn cần lấy toàn bộ 20 following của một profile, hãy đo riêng thời gian truyền, parse và cập nhật tài liệu. Khi hai request cùng đọc rồi ghi lại nguyên mảng, cần cơ chế chống ghi đè bản cập nhật của nhau.

**Thí nghiệm B.** Đếm 90.000 follower của một tài khoản bằng reverse index. Index tìm đúng dải nhưng COUNT còn phải duyệt các cạnh. Bảng `counts(target PRIMARY KEY,total)` trả một dòng. p95 của COUNT 2,607 ms, của counter 0,0073 ms. Đổi lại, sau khi ghi cạnh mới nhưng chưa chạy worker, nguồn đã là 90.001 còn counter vẫn là 90.000.

**Giao dịch và khôi phục.** Bài chạy hai transaction cục bộ. Transaction nguồn thay đổi cạnh; chỉ khi cạnh thực sự được thêm/xóa mới ghi sự kiện +1/−1 vào outbox cùng transaction. Worker dùng `event_id` bất biến. Cùng một transaction ở đích, worker chèn ID vào bảng đã áp dụng và chỉ cộng delta nếu chèn mới. ACK sau commit. Mã đầy đủ ở hàm `follow()`. Lab seed sẵn counter cho target 42; hệ thống có target mới cần UPSERT để khởi tạo counter.

```sql
-- Minh họa phần apply cho target đã có, cú pháp SQLite.
BEGIN;
INSERT OR IGNORE INTO applied(event_id) VALUES (?);
-- Ứng dụng chỉ chạy câu kế khi rowcount của INSERT bằng 1.
UPDATE counts SET total=total+? WHERE target=?;
COMMIT;
```

Lab ngắt worker sau UPDATE trước COMMIT, giao lại cùng event sau khi commit thành công, rồi unfollow và replay. Kết quả cuối là 90.000 ở cả hai phía và đúng hai sự kiện phân biệt. Ngoài production, theo dõi tuổi sự kiện chưa xử lý lâu nhất, định kỳ đối soát một mẫu counter với bảng cạnh. Backfill read model cần snapshot cùng watermark và replay phần sau watermark để tránh đếm hai lần. Nếu độ trễ cho phép bằng 0, cân nhắc cập nhật đồng bộ trong transaction và đo contention trên tài khoản nổi tiếng.

Đọc thêm về [transactional outbox và duplicate delivery](https://microservices.io/patterns/data/transactional-outbox.html).

## Bài 5. Partition theo tháng và vòng đời dữ liệu

**Sự cố.** Bên vận hành đối soát tháng 3 và cần loại bỏ dữ liệu hết hạn theo tháng. Chỉ mục trên thời gian có thể đủ cho truy vấn đọc. Partition có giá trị riêng nếu tách hoặc xóa cả kỳ dữ liệu là công việc lặp lại. Trước khi thay schema, hãy so cả hai lợi ích.

```sh
python3 labs/lab.py 5
# Khi Docker đang chạy. Lưu toàn bộ EXPLAIN, gồm cột partitions.
sh labs/mysql84.sh > mysql84-plan.txt
```

**Hai mức thực nghiệm.** Python tạo bốn bảng tháng trong SQLite và ứng dụng chọn thủ công bảng tháng 3. Bảng phẳng và bảng tháng cùng trả 44.996 dòng, tổng 26.959.078. p95 là 9,620 và 3,210 ms. Muốn kiểm chứng **optimizer tự prune**, chạy script MySQL. Script dựng container tạm, không publish cổng, chạy dữ liệu seed và dọn container sau khi xong. Kết quả MySQL dưới đây là tiêu chí để bạn đối chiếu khi chạy. Trong lần biên soạn, Docker chưa khởi động và MySQL cục bộ không khởi tạo được, nên không có số benchmark native.

```sql
-- Trích từ labs/mysql84.sql. Ví dụ rút gọn có đủ DDL để hiểu ranh giới.
CREATE TABLE events_by_month (
  id BIGINT NOT NULL, created DATE NOT NULL, amount INT NOT NULL,
  PRIMARY KEY(id,created)
) ENGINE=InnoDB PARTITION BY RANGE COLUMNS(created) (
  PARTITION p_before VALUES LESS THAN ('2026-03-01'),
  PARTITION p_mar    VALUES LESS THAN ('2026-04-01'),
  PARTITION p_future VALUES LESS THAN (MAXVALUE)
);

EXPLAIN FORMAT=TRADITIONAL SELECT SUM(amount) FROM events_by_month
WHERE created>='2026-03-01' AND created<'2026-04-01';
```

**Trong file plan của script thực tế**, tìm `orders_p`. Điều kiện `[01/03,01/04)` phải cho thấy `p_mar`. Truy vấn chỉ có `phone` có thể dùng index cục bộ nhưng phải xét nhiều partition. Đọc cột `partitions` và `key` cùng nhau. So ba phương án: bảng phẳng ban đầu, bảng partition, và bảng phẳng có `(created,amount)` đủ bao phủ. Nếu cách thứ ba đạt ngân sách, lý do chuyển sang partition có thể đến từ retention. Ở mô hình timestamp, tính biên tháng theo múi giờ nghiệp vụ rồi bind hai mốc UTC. Dùng khoảng nửa mở để bản ghi đúng 00:00 ngày đầu tháng sau chỉ thuộc một kỳ.

**Ba quyết định trước khi triển khai.**

1. Trong MySQL, mọi unique key trên bảng partition phải bao hàm cột partition key. `PRIMARY KEY(id,created)` cho phép cùng ID ở hai ngày. Nếu API hứa ID duy nhất toàn hệ thống, cần cơ chế khác có tính cưỡng chế, ví dụ bảng registry với `id PRIMARY KEY` trong cùng transaction. MySQL 8.4 không hỗ trợ foreign key trên bảng InnoDB có user-defined partitioning, cả chiều tham chiếu lẫn được tham chiếu. Kiểm kê các ràng buộc hiện tại trước khi chuyển bảng quan hệ.
2. Quản lý partition tương lai theo lịch. Với `MAXVALUE`, có thể tách phần chờ bằng `ALTER TABLE orders_p REORGANIZE PARTITION p_future INTO (PARTITION p_may VALUES LESS THAN ('2026-06-01'), PARTITION p_future VALUES LESS THAN (MAXVALUE));`. Kiểm tra dữ liệu đã đi vào phần chờ bao nhiêu và metadata lock khi đổi. Sau khi drop partition RANGE cũ nhất, một insert đến muộn có ngày quá khứ có thể rơi vào partition đầu tiên còn lại. Hãy quyết định rõ cửa nhận dữ liệu muộn và cách cách ly chúng.
3. Script drop tháng 1 trên **bản sao lab** và trả `retention_ok=1` nếu số dòng mất đi đúng bằng số dòng của partition đó. Trong vận hành, chốt cutoff và legal hold theo nghiệp vụ, xuất bản lưu, kiểm tra COUNT/SUM hoặc checksum và diễn tập restore trước khi bỏ dữ liệu gốc. `DROP PARTITION` tác động toàn kỳ. Đặt tên partition trong lệnh quản trị và kiểm tra lại biên của nó.

**Cửa hoàn thành.** Chứng minh cùng COUNT/SUM trước và sau. Nếu mới chạy SQLite, đánh dấu “mô phỏng đạt”, giữ ô xác nhận native mở cho đến khi có tên partition trong plan. Tài liệu [partition pruning](https://dev.mysql.com/doc/refman/8.4/en/partitioning-pruning.html), [quy tắc unique key](https://dev.mysql.com/doc/refman/8.4/en/partitioning-limitations-partitioning-keys-unique-keys.html) và [quản lý RANGE](https://dev.mysql.com/doc/refman/8.4/en/partitioning-management-range-list.html) và [giới hạn foreign key](https://dev.mysql.com/doc/refman/8.4/en/partitioning-limitations-storage-engines.html).

## Bài 6. Chọn shard key và xử lý fan-out

**Tình huống.** Hệ thống phục vụ nhiều hãng xe. API đối tác có `tenant_id` còn màn hình CSKH chỉ có số điện thoại. Nếu shard theo tenant, đơn hàng và chi tiết của một hãng dễ đặt cùng nơi. Dịch vụ CSKH sẽ phải trả chi phí tra cứu khác.

```sh
python3 labs/lab.py 6
```

```python
# Rút từ workload. shards là bốn connection độc lập.
shard_id = tenant_id % 4
orders = shards[shard_id].execute(
    "SELECT id FROM orders WHERE tenant=? AND phone=? ORDER BY id",
    (tenant_id, phone),
).fetchall()
# Khi thiếu tenant, truy từng shard có index phone rồi hợp nhất.
all_hits = sorted(row for db in shards for row in
                  db.execute("SELECT id FROM orders WHERE phone=?", (phone,)))
```

**Bằng chứng.** Bốn file DB độc lập có 22.264 / 112.272 / 23.192 / 22.272 đơn. Shard 1 giữ khoảng 62,4%. Truy vấn có tenant liên hệ một đích, còn truy bằng phone toàn hệ thống liên hệ bốn đích. Cả hai cùng trả năm ID trên trường hợp đã chọn. Thử giả lập bỏ phản hồi shard 1: số khớp còn 0. Với API yêu cầu đầy đủ, phải báo lỗi hoặc trả trạng thái incomplete có quy ước rõ. Trả một mảng rỗng như thể tìm thành công có thể khiến CSKH kết luận khách chưa mua vé.

**Diễn giải.** Bốn file cùng máy giúp kiểm tra router và hậu quả mất một shard. p95 tại đây không đo được RTT liên vùng, độc lập tài nguyên hay throughput của bốn máy. Với fan-out song song, latency phụ thuộc đích chậm nhất cộng thời gian merge. Fan-out cũng nhân số kết nối và QPS nội bộ. Đo thêm top tenant theo ghi/giây, byte/giây và hàng chờ pool. Phân bố row đều vẫn có thể có hot shard.

| Shard key | Access path được lợi | Chi phí phải xử lý |
|---|---|---|
| Tenant | Transaction đặt đơn cùng hãng, query đã có tenant | Hãng lớn quá nóng. Có thể tách riêng hoặc thêm bucket bên trong tenant, làm một số query phải fan-out. |
| Order ID đã băm | Tra một đơn từ ID, dàn ghi nếu hash phân bố tốt | Lịch sử khách và report theo hãng cần directory, read model hoặc fan-out. |
| Thời gian theo range | Di chuyển dữ liệu cũ nguyên kỳ | Gần như toàn bộ đơn mới có thể dồn vào range hiện tại. |
| Directory điện thoại → tập shard | Giảm fan-out ở màn hình CSKH | Một số điện thoại có thể tồn tại ở nhiều hãng. Phải xử lý đổi số, stale mapping, retry và đối soát với nguồn. |

**Khi phải chuyển shard.** Tách bucket logic khỏi số máy. Công thức trực tiếp `tenant % N` trong lab làm nhiều key đổi nhà khi N đổi. Ở production có thể dùng bucket ổn định và bảng ánh xạ bucket → shard có version. Chọn một bucket nhỏ, chụp snapshot có vị trí binlog/CDC, copy lịch sử, replay thay đổi theo khóa ổn định, đối chiếu count/checksum theo range và shadow-read mẫu. Khi bắt kịp, chặn writer cũ theo epoch, drain request cũ rồi đổi router. Nếu đã nhận ghi trên shard mới, quay lui cần đồng bộ ngược hoặc xử lý delta trước khi mở lại writer cũ. Với chuyển tiền hay giữ ghế, xác định nơi sở hữu invariant; hai shard commit riêng có thể để lại một nửa nghiệp vụ. Thử lỗi timeout sau commit bằng idempotency key.

Tài liệu về [Vitess, sharding và Primary Vindex](https://vitess.io/docs/24.0/reference/features/sharding/).

## Bài 7. Chia batch scan cho nhiều worker

**Sự cố.** Đối soát cuối ngày cần COUNT và SUM cho phần lớn đơn. Một index thêm vào đường ghi chưa chắc làm giảm đủ dữ liệu đọc. Ta chia miền ID thành khoảng rời nhau để từng worker tính subtotal rồi merge.

```sh
python3 labs/lab.py 7
python3 labs/lab.py 7 --rows 600000
```

```sql
-- Mỗi worker nhận một khoảng [lo, hi). Đọc cùng bộ dữ liệu cố định.
SELECT COUNT(*),SUM(amount) FROM orders
WHERE status='paid' AND id>=? AND id<?;
```

**Thiết kế đối chứng.** Đo cùng snapshot theo ba cách: một query scan, bốn khoảng nối tiếp, và chính bốn khoảng đó chạy đồng thời. Bốn khoảng mặc định là [1,45001), [45001,90001), [90001,135001), [135001,180001). p50 đo được 5,616 / 7,973 / 2,814 ms. Số liệu bao gồm mở connection cho từng chunk ở hai biến thể chia khoảng. Cả ba cho 154.286 đơn và tổng 92.494.315. Chia việc nhưng chạy nối tiếp chậm hơn trong lần đo này. Trên máy chỉ có một lõi hoặc storage đã bão hòa, bốn worker cùng lúc có thể còn chậm hơn. Khi đo thêm, thử giữ connection sống giữa các chunk và ghi rõ biến nào đã đổi.

**Đúng khi retry.** Ghép COUNT bằng tổng các COUNT và ghép SUM bằng tổng các SUM. Với AVG, dùng `SUM(tổng)/SUM(số dòng)` có xử lý tập rỗng. Với COUNT DISTINCT, cộng distinct của từng khoảng chỉ đúng khi các tập khóa cần đếm rời nhau. Mỗi kết quả trung gian nên có key `(job_id,snapshot_id,chunk_id)` duy nhất. Retry ghi đè subtotal cũ trong cùng transaction hoặc upsert theo key. Cộng lại vào một total toàn cục mỗi lần nhận message sẽ đếm trùng khi ACK bị mất.

**Snapshot và giới hạn tải.** Lab đóng băng dữ liệu trong lúc đo. Bốn connection đọc DB đang thay đổi có thể thấy bốn thời điểm khác nhau. Chốt bản sao nhất quán hoặc snapshot của nguồn analytical trước khi phân việc. High-watermark trên ID chỉ giải quyết một phần trường hợp append-only; nó không bắt được UPDATE/DELETE trên ID cũ. Theo dõi tốc độ từng worker, thời gian chunk chậm nhất, replication lag và p95 đặt vé trong khi chạy job. Tăng worker đến khi thêm worker không giảm thời gian hoàn tất hoặc làm đường online vượt ngân sách. Trên nhiều host, còn cần đo thời gian chuyển dữ liệu và lượng bytes shuffle. Đây là điểm khác biệt giữa lab trên một máy và thực thi kiểu MapReduce phân tán.

Đọc [MapReduce của Dean và Ghemawat](https://research.google/pubs/mapreduce-simplified-data-processing-on-large-clusters/).

## Bài 8. Thử nghiệm LSM, Bloom filter và compaction

**Tình huống.** Dịch vụ nhận nhiều lần cập nhật cùng một khóa. Một số request lại kiểm tra khóa chưa từng tồn tại. Khi đánh giá engine LSM, cần biết workload tốn thời gian ở flush, lookup hay compaction. Tạo thêm SQL index trên InnoDB không chuyển InnoDB sang LSM.

**Đường dữ liệu.** Với RocksDB ở cấu hình có WAL, một lần ghi đi qua write-ahead log và memtable. Khi flush, dữ liệu đã sắp xếp đi vào SST file. Compaction hợp nhất các file, xử lý phiên bản cũ/tombstone theo snapshot còn sống và chính sách engine. Khi dò theo key, filter có thể loại file chắc chắn không có key. Kết quả “có thể có” vẫn cần bước xác minh. Nếu nhiều key thực sự tồn tại ở file đang đọc, bật filter có thể đem lại ít lợi ích hơn và còn tiêu tốn RAM/CPU.

```sh
python3 labs/lab.py 8
```

**Thực nghiệm cơ chế.** Mô hình Python tạo tám sorted run, mỗi run có 2.000 key chẵn cùng miền. Phiên bản mới nhất xóa key 42. Tra 1.999 key lẻ nằm trong khoảng min/max của mọi run. Đếm một lần dò khi phải tìm nhị phân trong một run sau bước lọc.

| Biến thể | Kết quả trên 1.999 key vắng mặt |
|---|---|
| Tám run chưa gộp, tắt filter | 15.992 lần dò. |
| Cùng tám run, Bloom 10 bit/key với 7 vị trí hash | 184 lần dò do false positive. Kết quả đọc không đổi cho mọi key kiểm tra. |
| Full merge còn một run, tắt filter | 1.999 lần dò. Quá trình merge đọc 16.000 record, ghi lại 1.999 record còn sống. |

Thí nghiệm chạy trong RAM, đếm thao tác logic. Tám run có cùng bộ key nên filter cũng tương quan. Con số 184 không phải tỷ lệ false-positive chung cho mọi workload. Mô hình bỏ tombstone được vì đã hợp toàn bộ run và không có snapshot cũ. Gộp một phần trên dữ liệu thật mà bỏ tombstone sớm có thể khiến giá trị đã xóa xuất hiện trở lại.

**Đo thêm trên RocksDB thật.** Nếu có binary `db_bench`, xem trước `db_bench --help` để xác nhận build hỗ trợ `readmissing`, `bloom_bits`, `statistics`. Dùng hai thư mục trống khác nhau vì Bloom filter được tạo khi ghi SST. Tăng số key/giảm ngân sách cache nếu toàn bộ working set nằm trong RAM.

```sh
db_bench --version
root=$(mktemp -d)
for bits in 0 10; do
  db_bench --db="$root/db-$bits" --num=500000 --threads=1 --seed=42 \
    --value_size=256 --bloom_bits="$bits" --benchmarks=fillseq,compact,stats \
    --statistics=1 > "$root/build-$bits.log" 2>&1
  db_bench --db="$root/db-$bits" --use_existing_db=1 --num=500000 \
    --reads=200000 --threads=1 --seed=42 --bloom_bits="$bits" \
    --benchmarks=readmissing,stats --statistics=1 --histogram=1 \
    > "$root/read-$bits.log" 2>&1
done
echo "$root"
```

Ghi ops/s, phân vị latency, số Bloom hữu ích, block cache hit/miss, kích thước SST và số byte compaction nếu bản build xuất những metric đó. Kiểm tra log của cả hai pha trước khi so. Giữ cùng phiên bản, key size, compression, cache và durability. Để nghiên cứu write amplification, thêm workload ghi đè kéo dài nhiều vòng flush, quan sát backlog sau khi ngừng ghi. Tính **bytes ghi xuống storage / bytes logic ứng dụng ghi** với định nghĩa nhất quán về WAL, SST và thời điểm chốt. Không lấy số record của mô hình Python thay cho byte vật lý. Pha RocksDB là bài mở rộng chưa chạy khi biên soạn.

Tài liệu về [cấu trúc RocksDB](https://github.com/facebook/rocksdb/wiki/RocksDB-Overview), [Bloom filter](https://github.com/facebook/rocksdb/wiki/RocksDB-Bloom-Filter) và [db_bench](https://github.com/facebook/rocksdb/wiki/Benchmarking-tools).

## Bài toán tổng hợp. Ca trực ở dịch vụ bán vé

**Đề bài cho người học.** 08:15, tổng đài báo tìm vé chậm. Tenant lớn vừa mở bán ngày lễ. Màn hình lịch sử bị báo lặp đơn giữa hai trang; tài chính cần tổng doanh thu tháng trước, kể cả khi worker bị khởi động lại. Dữ liệu vận hành dự kiến 1,2 tỷ đơn, tăng 3 triệu/ngày. Một hãng chiếm 55% traffic giờ cao điểm. 70% lượt tìm của CSKH có tenant, 30% chỉ có điện thoại. Dữ liệu nóng lưu 90 ngày; báo cáo phải đọc được 18 tháng. Đây là giả định của đề bài. File lab chỉ có 180.000 dòng.

| Yêu cầu mô phỏng nghiệp vụ | Mục tiêu để thiết kế load test |
|---|---|
| Tra vé và trang kế tiếp | p95 end-to-end ≤ 80 ms tại 1.000 request đọc/giây, lỗi < 0,1%. Lấy hai endpoint riêng. |
| Nhận đặt vé | 300 ghi/giây, p95 ≤ 120 ms khi có đối soát. Một idempotency key chỉ tạo một đơn cho cùng tenant. |
| Báo cáo tháng | Chốt trên cùng snapshot trong 10 phút, sai số doanh thu bằng 0, chạy lại chunk không cộng đôi. |
| Thay đổi kiến trúc | Có thể dừng rollout khi p95 hoặc replication lag tăng quá ngân sách. Tra cứu toàn hệ thống không được âm thầm thiếu shard. |

**Làm phần này trước khi đọc lời giải.** Viết ba giả thuyết theo thứ tự ưu tiên. Với mỗi giả thuyết, ghi tín hiệu khiến bạn bác bỏ nó. Quyết định điều tra gì trước khi thêm index, tách bảng, tạo read model hoặc xin thêm máy.

```sh
python3 bai-tong-hop/case.py init case.sqlite
python3 bai-tong-hop/case.py check case.sqlite
python3 bai-tong-hop/case.py measure case.sqlite > case-before.json
# Tự sửa schema trên case.sqlite bằng sqlite3, hoặc sửa ba tệp truy-van/*.sql.
# Ví dụ chạy migration bạn vừa viết: sqlite3 case.sqlite < phuong-an-cua-toi.sql
python3 bai-tong-hop/case.py check case.sqlite
python3 bai-tong-hop/case.py measure case.sqlite > case-after.json
```

**Sáu phép kiểm tự động** bao gồm phone có/không có kết quả, feed của hai tenant với các dòng trùng ngày, report tháng có dữ liệu/tháng rỗng. Oracle tạo lại dữ liệu bằng Python rồi tính đáp án độc lập với SQL bạn sửa. File init từ chối ghi đè file cũ. Nếu muốn bắt đầu lại, chọn tên DB mới. Bộ test đọc kiểm tra thiết kế trên snapshot cố định. Hãy bổ sung bài thử ghi và cạnh tranh phù hợp với giải pháp của bạn.

**Nộp trước khi mở đáp án.**

1. Bảng ba endpoint gồm plan trước/sau, số dòng trả, p50, p95, thay đổi dung lượng, chi phí ghi dự kiến và số đã đo.
2. Hai test do bạn đặt: chèn đơn mới giữa hai trang, và retry sau khi đã commit nhưng trước ACK. Ghi invariant, cách tái hiện và bằng chứng. Với phần doanh thu, chọn snapshot và chỉ ra cách xử lý thanh toán hủy/đảo sau mốc chốt.
3. Sơ đồ hoặc mô tả đường đi của request chỉ có phone và request có tenant. Tính fan-out dự kiến, cách báo lỗi khi một shard chậm và điều kiện đủ để bắt đầu shard.
4. Kế hoạch rollout theo canary gồm tín hiệu dừng, rollback cho dữ liệu đã ghi và cách xác minh sau rollback. Tách ngân sách DB khỏi ngân sách API, ghi rõ những SLO chưa kiểm tra được trên laptop.

Tự chấm theo năm tiêu chí, mỗi tiêu chí 0–2: tính đúng, cách đo, chọn kỹ thuật theo workload, xử lý lỗi, triển khai/quay lui. 0 = chưa làm; 1 = có lập luận; 2 = có bằng chứng hoặc diễn tập. Mốc đề nghị là 8/10 và mục tính đúng đạt 2. Lời giải tham khảo nằm sau phần tự làm trong bản HTML và trong tệp riêng của bộ lab.

## Hướng nghiên cứu tiếp theo

| Câu hỏi | Thí nghiệm kế tiếp | Bằng chứng cần mang về |
|---|---|---|
| Index còn hiệu quả khi working set vượt RAM? | Tăng seed dần, cố định buffer pool trên MySQL test, trộn tenant nóng/lạnh. Chạy đủ lâu qua nhiều cửa sổ đọc/ghi. | Đồ thị p95 theo dữ liệu, buffer pool reads, CPU, IOPS, tỷ lệ lỗi; đánh dấu ngưỡng chuyển trạng thái. |
| Cardinality bị ước lượng sai ở tenant lớn? | Lưu `EXPLAIN ANALYZE` cùng query cho hai tenant trước/sau `ANALYZE TABLE`. Thử histogram cho cột lệch phù hợp trên MySQL test. | Tỷ số estimated/actual theo node, thay đổi plan, trường hợp cập nhật statistics không đủ giải quyết tương quan giữa cột. |
| Online DDL có thực sự nằm trong ngân sách vận hành? | Chạy tạo index trên bản sao có tải đại diện, giữ một transaction dài, quan sát metadata lock và thời điểm bắt đầu/kết thúc. | p95 ghi, thời gian chờ khóa, lag replica, dung lượng tạm và điểm dừng an toàn. |
| Read model có chịu được replay và rebuild? | Dừng worker 5 phút, phát lại sự kiện, rebuild counter từ snapshot rồi bắt kịp CDC. | Tuổi event cũ nhất, thời gian bắt kịp, drift khi đối chiếu, bằng chứng không nhân đôi delta. |
| Sharding có đáng hơn nâng cấu hình hay tách báo cáo? | Replay cùng lưu lượng, cùng ngân sách hạ tầng trên một máy, tách reporting, rồi cụm nhiều máy. Thử failover một shard. | Throughput tại p95 mục tiêu, chi phí/1.000 request, tỷ lệ fan-out và thời gian khôi phục. |
| Engine LSM giữ được tốc độ ghi bao lâu? | Chạy overwrite đủ để compaction ở trạng thái ổn định, thêm lượt đọc miss và scan dải dài. | Write/read/space amplification, write stall, compaction debt, tuổi snapshot và p99 trong lúc compaction. |

Khi viết báo cáo kỹ thuật cho team, mở đầu bằng request bị ảnh hưởng và invariant nghiệp vụ. Sau đó đưa plan, kết quả đối chứng, chi phí mới và quyết định có thể quay lui. Một con số được đo trong đúng điều kiện có giá trị hơn việc suy thời gian của bảng một tỷ dòng từ một phép nhân trên laptop.
