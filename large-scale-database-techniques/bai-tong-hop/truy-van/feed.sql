SELECT id,created FROM orders WHERE tenant=:tenant AND status='paid'
  AND (created,id)<(:created,:id)
ORDER BY created DESC,id DESC LIMIT 30;
