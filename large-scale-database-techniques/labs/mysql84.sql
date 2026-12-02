-- Chạy bằng mysql84.sh trên instance học tập mới. File SQL cố ý dừng nếu DB đã tồn tại.
CREATE DATABASE shuttle_scale_lab;
USE shuttle_scale_lab;
CREATE TABLE digit (d INT PRIMARY KEY);
INSERT INTO digit VALUES (0),(1),(2),(3),(4),(5),(6),(7),(8),(9);
CREATE TABLE orders (
  id BIGINT PRIMARY KEY, tenant INT NOT NULL, phone CHAR(10) NOT NULL,
  status VARCHAR(12) NOT NULL, created DATE NOT NULL, amount INT NOT NULL
) ENGINE=InnoDB;
INSERT INTO orders
SELECT i, IF(MOD(i,2)=0,1,2+MOD(i,97)), CONCAT('09',LPAD(MOD(i,40000),8,'0')),
       IF(MOD(i,7)=0,'cancelled','paid'),
       DATE_ADD(DATE_ADD('2026-01-01', INTERVAL MOD(FLOOR(i/28),4) MONTH),
                INTERVAL MOD(i,28) DAY), 100+MOD(i,1000)
FROM (SELECT 1+a.d+10*b.d+100*c.d+1000*d.d+10000*e.d+100000*f.d AS i
      FROM digit a CROSS JOIN digit b CROSS JOIN digit c
      CROSS JOIN digit d CROSS JOIN digit e CROSS JOIN digit f) seq
WHERE i<=180000;
ANALYZE TABLE orders;
SELECT VERSION(), COUNT(*), SUM(amount) FROM orders;
EXPLAIN ANALYZE SELECT id FROM orders WHERE phone='0900000042' ORDER BY id;
CREATE INDEX ix_phone ON orders(phone);
ANALYZE TABLE orders;
EXPLAIN ANALYZE SELECT id FROM orders WHERE phone='0900000042' ORDER BY id;
EXPLAIN ANALYZE SELECT id,created FROM orders WHERE tenant=1 AND status='paid'
                ORDER BY created DESC,id DESC LIMIT 30 OFFSET 20000;
CREATE INDEX ix_feed ON orders(tenant,status,created DESC,id DESC);
ANALYZE TABLE orders;
EXPLAIN ANALYZE SELECT id,created FROM orders WHERE tenant=1 AND status='paid'
                ORDER BY created DESC,id DESC LIMIT 30 OFFSET 20000;
-- Ranh giới là dòng ngay trước trang cần lấy. API thực dùng cursor ở response trước.
SELECT created,id INTO @c,@i FROM orders WHERE tenant=1 AND status='paid'
ORDER BY created DESC,id DESC LIMIT 1 OFFSET 19999;
EXPLAIN ANALYZE SELECT id,created FROM orders WHERE tenant=1 AND status='paid'
  AND (created<@c OR (created=@c AND id<@i))
  ORDER BY created DESC,id DESC LIMIT 30;
CREATE TABLE orders_p (
  id BIGINT NOT NULL, tenant INT NOT NULL, phone CHAR(10) NOT NULL,
  status VARCHAR(12) NOT NULL, created DATE NOT NULL, amount INT NOT NULL,
  PRIMARY KEY(id, created), KEY ix_phone (phone),
  KEY ix_feed (tenant,status,created DESC,id DESC)
) ENGINE=InnoDB PARTITION BY RANGE COLUMNS(created) (
  PARTITION p_jan VALUES LESS THAN ('2026-02-01'),
  PARTITION p_feb VALUES LESS THAN ('2026-03-01'),
  PARTITION p_mar VALUES LESS THAN ('2026-04-01'),
  PARTITION p_apr VALUES LESS THAN ('2026-05-01'),
  PARTITION p_future VALUES LESS THAN (MAXVALUE)
);
INSERT INTO orders_p SELECT * FROM orders;
ANALYZE TABLE orders_p;
EXPLAIN FORMAT=TRADITIONAL SELECT SUM(amount) FROM orders_p
  WHERE created>='2026-03-01' AND created<'2026-04-01';
EXPLAIN FORMAT=TRADITIONAL SELECT id FROM orders_p WHERE phone='0900000042';
EXPLAIN ANALYZE SELECT COUNT(*),SUM(amount) FROM orders
  WHERE created>='2026-03-01' AND created<'2026-04-01';
EXPLAIN ANALYZE SELECT COUNT(*),SUM(amount) FROM orders_p
  WHERE created>='2026-03-01' AND created<'2026-04-01';
-- Đối thủ mạnh hơn cho partition: bảng phẳng có index trên thời gian và amount.
CREATE INDEX ix_date_amount ON orders(created,amount);
EXPLAIN ANALYZE SELECT COUNT(*),SUM(amount) FROM orders
  WHERE created>='2026-03-01' AND created<'2026-04-01';
SELECT src, COUNT(*), SUM(amount) FROM
  (SELECT 'flat' src,amount FROM orders WHERE created>='2026-03-01' AND created<'2026-04-01'
   UNION ALL
   SELECT 'partitioned',amount FROM orders_p WHERE created>='2026-03-01' AND created<'2026-04-01') s
GROUP BY src;
-- Chỉ xóa partition trên bảng bản sao trong container lab.
SELECT COUNT(*) INTO @jan FROM orders_p PARTITION(p_jan);
ALTER TABLE orders_p DROP PARTITION p_jan;
SELECT (SELECT COUNT(*) FROM orders) - (SELECT COUNT(*) FROM orders_p) = @jan AS retention_ok;
SELECT COUNT(*) AS march_after, SUM(amount) AS march_amount_after
FROM orders_p WHERE created>='2026-03-01' AND created<'2026-04-01';
