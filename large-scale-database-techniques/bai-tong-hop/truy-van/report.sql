SELECT COUNT(*),COALESCE(SUM(amount),0) FROM orders WHERE status='paid'
  AND created>=:lo AND created<:hi;
