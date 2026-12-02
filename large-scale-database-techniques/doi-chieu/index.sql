-- Chỉ trên bản case.sqlite học tập; mỗi index là một thử nghiệm riêng.
CREATE INDEX ix_phone_tenant ON orders(phone,tenant,id);
CREATE INDEX ix_feed ON orders(tenant,status,created DESC,id DESC);
CREATE INDEX ix_report ON orders(status,created,amount);
ANALYZE;
