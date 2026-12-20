"""Independent, deliberately simple reference computations on small integer data."""
from collections import Counter, defaultdict
from contextlib import closing
from itertools import groupby
import random
import sqlite3


def fixture(seed):
    rng = random.Random(seed)
    if seed == 0:
        return [], []
    events = [(1, 0, 0, None), (2, 1, -1, -8), (3, 1, 1, 5), (4, 1, 1, -2),
              (5, 1, 2, 5), (6, 1, 7, None), (7, 1, 8, 1)]
    spans = [(1, 0, 10), (1, 1, 2), (1, 4, 6), (1, 10, 12), (2, 0, 1), (2, 0, 1)]
    for i in range(8, 68):
        events.append((i, rng.randint(2, 5), rng.randint(-3, 12),
                       rng.choice([None, -9, -3, -1, 0, 2, 2, 4, 7])))
        start = rng.randint(-5, 15)
        spans.append((rng.randint(3, 5), start, start + rng.randint(1, 7)))
    rng.shuffle(events)
    rng.shuffle(spans)
    return events, spans


def reference(task, events, spans):
    if task in ("capacity", "islands"):
        active = defaultdict(Counter)
        for acct, lo, hi in spans:
            active[acct].update(range(lo, hi))
        for acct, times in active.items():
            if task == "capacity":
                peak = max(times.values())
                yield acct, peak, list(times.values()).count(peak)
            else:
                for _, group in groupby(enumerate(sorted(times)), lambda x: x[1] - x[0]):
                    days = [day for _, day in group]
                    yield acct, days[0], days[-1] + 1
        return
    accounts = defaultdict(list)
    for i, acct, t, val in events:
        accounts[acct].append((t, i, val))
    for acct, rows in accounts.items():
        rows.sort()
        known = [r for r in rows if r[2] is not None]
        if task == "latest":
            if known:
                yield acct, known[-1][2]
        elif task == "rank":
            top = sorted({v for _, _, v in known}, reverse=True)[:2]
            for _, i, val in known:
                if val in top:
                    yield acct, i
        elif task == "window":
            for t, i, _ in rows:
                yield i, len({v for d, _, v in known if t - 6 <= d <= t})
        elif task == "asof":
            for t, i, _ in rows:
                yield i, next((v for d, _, v in reversed(known) if d < t), None)
        elif task == "streak":
            total = Counter()
            for t, _, val in known:
                total[t] += val
            days = sorted(d for d in total if total[d] > 0)
            if days:
                runs = [[d for _, d in g] for _, g in groupby(enumerate(days), lambda p: p[1]-p[0])]
                best = max(runs, key=len)
                yield acct, best[0], len(best)
        elif task == "fifo":
            stock = []
            for _, i, val in known:
                if val > 0:
                    stock.extend([i] * val)
                elif val < 0:
                    del stock[:-val]
            yield from Counter(stock).items()
        else:
            raise ValueError(task)


def check(task, sql, seed):
    events, spans = fixture(seed)
    expected = Counter(reference(task, events, spans))
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("CREATE TABLE events(id INTEGER PRIMARY KEY,acct INT,t INT,val INT);"
                         "CREATE TABLE spans(acct INT,lo INT,hi INT);")
        db.executemany("INSERT INTO events VALUES (?,?,?,?)", events)
        db.executemany("INSERT INTO spans VALUES (?,?,?)", spans)
        db.execute("PRAGMA query_only=ON")
        allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
                   sqlite3.SQLITE_RECURSIVE}
        def authorize(op, a, b, database, source):
            if op not in allowed or (b or "").lower() in {"load_extension", "readfile", "writefile"}:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        db.set_authorizer(authorize)
        budget = iter(range(500))
        db.set_progress_handler(lambda: next(budget, None) is None, 10000)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        try:
            return Counter(db.execute(sql).fetchmany(sum(expected.values()) + 1)) == expected
        except sqlite3.Error:
            return False
