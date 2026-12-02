"""Hai thí nghiệm của bài tổng hợp. Chạy trên bản sao trong RAM; file nguồn chỉ dùng để đọc."""
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

if len(sys.argv)!=2 or not Path(sys.argv[1]).is_file():
    raise SystemExit("Cách chạy: python3 doi-chieu/failure.py case.sqlite")
with closing(sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+"?mode=ro",uri=True)) as src, closing(sqlite3.connect(":memory:")) as db:
    src.backup(db)
    feed = "SELECT id,created FROM orders WHERE tenant=1 AND status='paid'"
    sort = " ORDER BY created DESC,id DESC LIMIT 30"
    page1 = db.execute(feed+sort).fetchall()
    old_page2 = db.execute(feed+sort+" OFFSET 30").fetchall()
    new_id = db.execute("SELECT max(id)+1 FROM orders").fetchone()[0]
    db.execute("INSERT INTO orders VALUES(?,1,'0909999999','paid','2026-05-01',101)",(new_id,))
    offset2 = db.execute(feed+sort+" OFFSET 30").fetchall()
    last_id, last_date = page1[-1]
    cursor2 = db.execute(feed+" AND (created,id)<(?,?)"+sort,(last_date,last_id)).fetchall()
    assert page1[-1] in offset2 and cursor2==old_page2
    print("PASS trang ổn định: OFFSET lặp", page1[-1], "| cursor khớp 30 dòng ban đầu")

    db.executescript("""
    CREATE TABLE tickets(tenant INTEGER,req TEXT,payload TEXT,amount INTEGER,
                         PRIMARY KEY(tenant,req));
    CREATE TABLE postings(job TEXT,snapshot TEXT,chunk INTEGER,subtotal INTEGER,
                          PRIMARY KEY(job,snapshot,chunk));
    """)
    def book(tenant,req,payload,amount):
        with db:
            db.execute("INSERT OR IGNORE INTO tickets VALUES(?,?,?,?)",(tenant,req,payload,amount))
            old = db.execute("SELECT payload,amount FROM tickets WHERE tenant=? AND req=?",(tenant,req)).fetchone()
            if old!=(payload,amount): raise ValueError("cùng key nhưng payload thay đổi")
    book(1,"R1","trip-A",120)
    book(1,"R1","trip-A",120)  # mô phỏng mất ACK sau commit
    try: book(1,"R1","trip-B",90)
    except ValueError: pass
    else: raise AssertionError("phải từ chối payload xung đột")
    book(2,"R1","trip-B",90)
    assert db.execute("SELECT count(*),sum(amount) FROM tickets").fetchone()==(2,210)
    print("PASS retry đặt vé: hai tenant, hai đơn; từ chối payload xung đột")

    base = "SELECT COALESCE(SUM(amount),0) FROM orders WHERE status='paid' AND created>='2026-03-01' AND created<'2026-04-01'"
    def post(chunk):
        lo,hi = 1+chunk*50000,1+(chunk+1)*50000
        subtotal = db.execute(base+" AND id>=? AND id<?",(lo,hi)).fetchone()[0]
        with db:
            db.execute("""INSERT INTO postings VALUES('month','snapshot-1',?,?)
              ON CONFLICT(job,snapshot,chunk) DO UPDATE SET subtotal=excluded.subtotal""",(chunk,subtotal))
    chunks = (new_id+49999)//50000
    for chunk in range(chunks): post(chunk)
    post(0)
    recorded = db.execute("SELECT count(*),sum(subtotal) FROM postings").fetchone()
    assert recorded==(chunks,db.execute(base).fetchone()[0])
    print("PASS phát lại chunk: số chunk và tổng tháng 3", recorded)
