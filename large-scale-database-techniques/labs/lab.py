"""Python 3.9+, chỉ dùng thư viện chuẩn. Mỗi bài tạo dữ liệu riêng trong thư mục tạm."""
import argparse
import bisect
import hashlib
import json
import math
import platform
import sqlite3
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

PHONE = "0900000042"
FIND = "SELECT id FROM orders WHERE phone=? ORDER BY id"
FEED = """SELECT id,created FROM orders WHERE tenant=1 AND status='paid'
          ORDER BY created DESC,id DESC"""
INDEX = "CREATE INDEX ix_feed ON orders(tenant,status,created DESC,id DESC)"
MONTHS = ("01", "02", "03", "04")


def sample(action, rounds=21):
    action()  # làm nóng đúng truy vấn cần đo
    values = []
    for _ in range(rounds):
        start = time.perf_counter_ns()
        action()
        values.append((time.perf_counter_ns() - start) / 1e6)
    values.sort()
    return {"n": rounds, "p50_ms": round(statistics.median(values), 4),
            "p95_ms": round(values[math.ceil(.95 * rounds) - 1], 4)}


def rows(db, sql, args=()):
    return db.execute(sql, args).fetchall()


def plan(db, sql, args=()):
    return [r[-1] for r in rows(db, "EXPLAIN QUERY PLAN " + sql, args)]


def measure(db, sql, args=()):
    return {"plan": plan(db, sql, args), **sample(lambda: rows(db, sql, args))}


def order(i):
    month = MONTHS[(i // 28) % 4]
    created = f"2026-{month}-{i % 28 + 1:02d}"
    return (i, 1 if i % 2 == 0 else 2 + i % 97, f"09{i % 40000:08d}",
            "cancelled" if i % 7 == 0 else "paid", created, 100 + i % 1000)


def init_orders(db, n):
    db.execute("""CREATE TABLE orders(id INTEGER PRIMARY KEY,tenant INTEGER,
               phone TEXT,status TEXT,created TEXT,amount INTEGER)""")
    db.executemany("INSERT INTO orders VALUES(?,?,?,?,?,?)", (order(i) for i in range(1, n+1)))
    db.commit()


def scan(db, n):
    point = rows(db, FIND, (PHONE,))
    report = "SELECT COUNT(*), SUM(amount) FROM orders WHERE status='paid'"
    expect = [i for i in range(1, n+1) if i % 40000 == 42]
    assert [r[0] for r in point] == expect
    answer = rows(db, report)[0]
    assert answer == (n - n//7, sum(100+i%1000 for i in range(1,n+1) if i%7))
    return {"lookup_matches": len(point), "lookup": measure(db, FIND, (PHONE,)),
            "batch_count_sum": answer, "batch": measure(db, report)}


def index(db, n):
    original = rows(db, FIND, (PHONE,))
    baseline = measure(db, FIND, (PHONE,))
    size_sql = "SELECT page_count * page_size FROM pragma_page_count, pragma_page_size"
    before_bytes = rows(db, size_sql)[0][0]
    # Hai phép ghi cùng dữ liệu, cùng transaction; rollback giữ dataset ổn định.
    new_rows = [order(i) for i in range(n+1,n+2001)]
    def write_batch():
        db.execute("BEGIN")
        db.executemany("INSERT INTO orders VALUES(?,?,?,?,?,?)", new_rows)
        db.rollback()
    w0 = sample(write_batch, 9)
    db.execute("CREATE INDEX ix_phone ON orders(phone)")
    db.execute("ANALYZE")
    after_bytes = rows(db,size_sql)[0][0]
    assert rows(db, FIND, (PHONE,)) == original
    assert not rows(db, FIND, ("0999999999",))
    bad = "SELECT id FROM orders WHERE substr(phone,-4)='0042'"
    return {"before": baseline, "after": measure(db,FIND,(PHONE,)),
            "matches": len(original), "extra_db_bytes_including_stats": after_bytes-before_bytes,
            "write_2000_then_rollback_ms_before": w0, "write_2000_then_rollback_ms_after": sample(write_batch,9),
            "suffix_plan": plan(db,bad)}


def composite(db, n):
    take = 30
    skip = min(20000, rows(db, "SELECT COUNT(*) FROM orders WHERE tenant=1 AND status='paid'")[0][0]//2)
    paged = FEED + " LIMIT ? OFFSET ?"
    args = (take,skip)
    expected = rows(db,paged,args)
    base = measure(db,paged,args)
    db.execute(INDEX)
    db.execute("ANALYZE")
    assert rows(db,paged,args) == expected
    prev = rows(db,FEED+" LIMIT 1 OFFSET ?",(skip-1,))[0]
    cursor_sql = FEED.replace("ORDER BY","AND (created,id)<(?,?) ORDER BY") + " LIMIT ?"
    cursor_args = (prev[1],prev[0],take)
    assert rows(db,cursor_sql,cursor_args) == expected
    return {"offset_rows": skip, "page_size": take, "before": base,
            "indexed_offset": measure(db,paged,args), "cursor": measure(db,cursor_sql,cursor_args),
            "page_first_last": [expected[0],expected[-1]]}


def follow(db, n):
    db.executescript("""
    CREATE TABLE follows(follower INTEGER, target INTEGER,PRIMARY KEY(follower,target));
    CREATE INDEX ix_target ON follows(target,follower);
    CREATE TABLE counts(target INTEGER PRIMARY KEY,total INTEGER NOT NULL);
    CREATE TABLE outbox(event_id INTEGER PRIMARY KEY,target INTEGER,delta INTEGER);
    CREATE TABLE applied(event_id INTEGER PRIMARY KEY);
    """)
    db.executemany("INSERT INTO follows VALUES(?,?)",((i,42 if i % 2 else 100+i%131) for i in range(1,n+1)))
    db.execute("INSERT INTO counts SELECT target,COUNT(*) FROM follows GROUP BY target")
    db.commit()
    truth = "SELECT count(*) FROM follows WHERE target=42"
    view = "SELECT total FROM counts WHERE target=42"
    def check_total(): return rows(db,truth)[0][0],rows(db,view)[0][0]
    assert check_total()[0] == check_total()[1]
    before,after = measure(db,truth),measure(db,view)
    with db:
        inserted = db.execute("INSERT OR IGNORE INTO follows VALUES(?,42)",(n+1,)).rowcount
        if inserted:
            db.execute("INSERT INTO outbox(target,delta) VALUES(42,1)")
    stale = check_total()
    assert stale[0] == stale[1]+1
    def apply(event, fail=False):
        ident, target, delta = event
        with db:
            if db.execute("INSERT OR IGNORE INTO applied VALUES(?)",(ident,)).rowcount:
                db.execute("UPDATE counts SET total=total+? WHERE target=?",(delta,target))
                if fail: raise RuntimeError("crash before commit")
    event = rows(db,"SELECT * FROM outbox ORDER BY event_id")[0]
    try: apply(event,True)
    except RuntimeError: pass
    assert check_total() == stale and not rows(db,"SELECT * FROM applied")
    apply(event)
    apply(event)  # đã commit, bị giao lại vì chưa ACK
    with db:
        removed = db.execute("DELETE FROM follows WHERE follower=? AND target=42",(n+1,)).rowcount
        if removed: db.execute("INSERT INTO outbox(target,delta) VALUES(42,-1)")
    for event in rows(db,"SELECT * FROM outbox ORDER BY event_id"): apply(event)
    assert check_total() == ((n+1)//2, (n+1)//2)
    final_totals = check_total()
    # Thêm tình huống một profile có nhiều following, đo lookup membership.
    fanout = min(n,10000)
    db.execute("CREATE TABLE profile(id INTEGER PRIMARY KEY,following TEXT NOT NULL)")
    db.execute("INSERT INTO profile VALUES(1,?)",(json.dumps(list(range(1,fanout+1))),))
    db.executemany("INSERT INTO follows VALUES(?,?)",((n+9,j) for j in range(1,fanout+1)))
    member_json = "SELECT EXISTS(SELECT 1 FROM profile,json_each(profile.following) j WHERE profile.id=1 AND j.value=?)"
    member_edge = "SELECT EXISTS(SELECT 1 FROM follows WHERE follower=? AND target=?)"
    for target in (fanout,fanout+1):
        assert rows(db,member_json,(target,)) == rows(db,member_edge,(n+9,target))
    return {"json_array_items":fanout, "json_membership":measure(db,member_json,(fanout,)),
            "edge_membership":measure(db,member_edge,(n+9,fanout)),
            "edge_count": before, "summary": after, "before_worker_source_view": stale,
            "after_replay_unfollow": final_totals, "distinct_applied": rows(db,"SELECT COUNT(*) FROM applied")[0][0]}


def partition(db,n):
    total = rows(db,"SELECT count(*),sum(amount) FROM orders")[0]
    for m in MONTHS:
        db.execute(f"CREATE TABLE m{m} AS SELECT * FROM orders WHERE substr(created,6,2)=?",(m,))
    sql = "SELECT count(*),sum(amount) FROM {} WHERE created>='2026-03-01' AND created<'2026-04-01'"
    flat = sql.format("orders")
    part = sql.format("m03")
    values = rows(db,flat)[0]
    assert rows(db,part)[0] == values
    per_month = [rows(db,f"SELECT COUNT(*),sum(amount) FROM m{m}")[0] for m in MONTHS]
    assert tuple(map(sum,zip(*per_month))) == total
    return {"mode":"explicit_month_tables_sqlite", "rows_by_month":[r[0] for r in per_month],
            "march_count_sum":values, "flat":measure(db,flat), "march_only":measure(db,part)}


def shard(root,n):
    shards = [sqlite3.connect(root / f"shard-{j}.db") for j in range(4)]
    try:
        for db in shards:
            db.executescript("CREATE TABLE orders(id INTEGER PRIMARY KEY,tenant INTEGER,phone TEXT); CREATE INDEX ix_phone ON orders(phone)")
        for i in range(1,n+1):
            ident,tenant,phone,*_ = order(i)
            shards[tenant%4].execute("INSERT INTO orders VALUES(?,?,?)",(ident,tenant,phone))
        for db in shards: db.commit()
        # Chọn khách số 42, luôn ở tenant 1 trong seed này.
        def local(): return rows(shards[1%4],"SELECT id FROM orders WHERE tenant=? AND phone=? ORDER BY id",(1,PHONE))
        def scatter(): return sorted(v for db in shards for v in rows(db,FIND,(PHONE,)))
        expected = [(i,) for i in range(1,n+1) if i%40000==42]
        assert local() == scatter() == expected
        sizes = [rows(db,"SELECT count(*) FROM orders")[0][0] for db in shards]
        assert sum(sizes) == n
        missing = sorted(v for j,db in enumerate(shards) if j!=1 for v in rows(db,FIND,(PHONE,)))
        return {"rows_per_shard": sizes, "targeted_visits":1,"scatter_visits":4,
                "targeted":sample(local), "serial_scatter":sample(scatter),
                "true_matches":len(expected), "matches_if_shard_1_skipped":len(missing)}
    finally:
        for db in shards: db.close()


def batch(db,path,n):
    sql = "SELECT COUNT(*),SUM(amount) FROM orders WHERE status='paid'"
    def whole(): return rows(db,sql)[0]
    # Bản sao học tập được giữ bất biến trong toàn bộ phép đo.
    spans = [(n*j//4+1,n*(j+1)//4+1) for j in range(4)]
    def partial(span):
        with closing(sqlite3.connect(path)) as reader:
            return rows(reader,sql+" AND id>=? AND id<?",span)[0]
    def merge(parts): return tuple(sum(col) for col in zip(*parts))
    def serial(): return merge(map(partial,spans))
    with ThreadPoolExecutor(max_workers=4) as pool:
        def parallel(): return merge(pool.map(partial,spans))
        assert whole() == serial() == parallel()
        # Mỗi shard kết quả được ghi đè theo ID chunk khi retry.
        parts = {span:partial(span) for span in spans}
        parts[spans[0]] = partial(spans[0])
        assert merge(parts.values()) == whole()
        return {"rows_sum":whole(), "spans":spans,"one_scan":sample(whole,11),
                "four_serial":sample(serial,11),"four_parallel":sample(parallel,11)}


class Bloom:
    def __init__(self, keys):
        self.bits = bytearray((len(keys)*10+7)//8)
        for key in keys:
            for pos in self.positions(key):
                self.bits[pos//8] |= 1 << (pos%8)

    def positions(self, key):
        digest = hashlib.blake2b(str(key).encode(),digest_size=16).digest()
        a = int.from_bytes(digest[:8],"little")
        b = int.from_bytes(digest[8:],"little") | 1
        return [(a+i*b) % (len(self.bits)*8) for i in range(7)]

    def maybe(self,key):
        return all(self.bits[p//8] & (1 << (p%8)) for p in self.positions(key))


def lsm():
    # Mô hình trong RAM: mỗi run chứa phiên bản mới của 2.000 key chẵn.
    runs = []
    for version in range(8):
        entries = {2*j:version for j in range(2000)}
        if version == 7: entries[42] = None  # tombstone
        keys = sorted(entries)
        runs.append((keys,entries,Bloom(keys)))
    def lookup(key,tables,bloom):
        probes = 0
        for keys,entries,flt in reversed(tables):
            if bloom and not flt.maybe(key): continue
            probes += 1
            pos = bisect.bisect_left(keys,key)
            if pos<len(keys) and keys[pos]==key: return entries[key],probes
        return None,probes
    merged = {}
    for _,kv,_ in runs: merged.update(kv)
    live = {k:v for k,v in merged.items() if v is not None}
    compacted = [(sorted(live),live,Bloom(live))]
    misses = list(range(1,3999,2))
    for key in range(4000):
        old = lookup(key,runs,False)[0]
        assert old == lookup(key,runs,True)[0] == lookup(key,compacted,True)[0]
    def probes(tables,use_filter):
        return sum(lookup(k,tables,use_filter)[1] for k in misses)
    return {"mode":"educational_in_memory_sorted_runs", "runs":len(runs),"absent_keys":len(misses),
            "probes_before":probes(runs,False),"probes_with_bloom":probes(runs,True),
            "probes_one_merged_run_no_filter":probes(compacted,False),
            "records_read_during_merge":sum(len(keys) for keys,_,_ in runs),
            "records_written_by_merge":len(live),"deleted_key_after_merge":lookup(42,compacted,True)[0]}


def execute(lab,n):
    with tempfile.TemporaryDirectory(prefix="shuttle-db-") as folder:
        root = Path(folder)
        path = root / "orders.sqlite"
        if lab == 8: return lsm()
        if lab == 6: return shard(root,n)
        with closing(sqlite3.connect(path)) as db:
            if lab == 4: return follow(db,n)
            init_orders(db,n)
            if lab == 7: return batch(db,path,n)
            return {1:scan,2:index,3:composite,5:partition}[lab](db,n)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("lesson",choices=list("12345678")+["all"])
    p.add_argument("--rows",type=int,default=180000)
    args = p.parse_args()
    if args.rows < 1000: p.error("--rows phải từ 1.000 trở lên")
    labs = range(1,9) if args.lesson=="all" else [int(args.lesson)]
    result = {"engine":sqlite3.sqlite_version,"python":platform.python_version(),"platform":platform.system()+" "+platform.machine(),
              "rows_requested":args.rows,"cache":"warm; single client; synthetic data","labs":{}}
    for lesson in labs:
        result["labs"][str(lesson)] = execute(lesson,args.rows)
    print(json.dumps(result,indent=2,ensure_ascii=False))
