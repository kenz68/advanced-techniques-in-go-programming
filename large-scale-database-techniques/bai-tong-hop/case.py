"""Bộ dữ liệu độc lập với 8 lab. Giữ bản sao trước khi thử migration của bạn."""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "labs"))
from lab import init_orders, measure, order, rows

N = 180000
p = argparse.ArgumentParser()
p.add_argument("action",choices=["init","check","measure"])
p.add_argument("db",type=Path)
a = p.parse_args()
if a.action=="init" and a.db.exists(): p.error("Hãy chọn tên tệp DB mới.")
if a.action!="init" and not a.db.is_file(): p.error("Chạy init trước.")
with closing(sqlite3.connect(a.db)) as db:
    if a.action=="init":
        init_orders(db,N)
        print(f"Đã tạo {a.db} với {N:,} đơn.")
    else:
        queries = {k:(HERE/"truy-van"/(k+".sql")).read_text().strip() for k in ("phone","feed","report")}
        tests = {"phone":[{"tenant":1,"phone":"0900000042"},{"tenant":2,"phone":"0999999999"}],
                 "feed":[{"tenant":1,"created":"2026-03-15","id":90000},{"tenant":5,"created":"2026-02-01","id":50000}],
                 "report":[{"lo":"2026-03-01","hi":"2026-04-01"},{"lo":"2027-01-01","hi":"2027-02-01"}]}
        if a.action=="measure":
            print(json.dumps({k:measure(db,q,tests[k][0]) for k,q in queries.items()},indent=2))
        else:
            data = [order(i) for i in range(1,N+1)]
            for k,params in tests.items():
                for v in params:
                    if k=="phone":
                        want = [(i,) for i,t,ph,s,d,amt in data if t==v["tenant"] and ph==v["phone"]]
                    elif k=="feed":
                        matches = [(i,d) for i,t,ph,s,d,amt in data if t==v["tenant"] and s=="paid" and (d,i)<(v["created"],v["id"])]
                        want = sorted(matches,key=lambda r:(r[1],r[0]),reverse=True)[:30]
                    else:
                        values = [amt for i,t,ph,s,d,amt in data if s=="paid" and v["lo"]<=d<v["hi"]]
                        want = [(len(values),sum(values))]
                    got = rows(db,queries[k],v)
                    if got!=want: raise SystemExit(f"FAIL {k} {v}: {got[:2]} vs {want[:2]}")
                    print("PASS",k,v)
