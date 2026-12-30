"""Performance tests against the limits for SRS 5.1."""
import statistics
import threading
import time
import tracemalloc

import pytest

from conftest import add, login, make_db
from pharmacy.controllers import build
from pharmacy.controllers.reports import format_report
from pharmacy.db import DatabaseManager


@pytest.fixture
def perf(tmp_path):
    database = make_db(str(tmp_path / "perf.db"))
    yield database, login(build(database))
    database.close()


def seed_bulk(db, medicines=10_000, sales=0):
    """Every 7th medicine is low on stock."""
    db.begin_transaction()
    for i in range(medicines):
        db.execute_update("INSERT INTO MEDICINE VALUES (?, ?, 1.0, ?, '2030-01-01', 10)",
                          (f"M{i:05}", f"Medicine {i}", 1 if i % 7 == 0 else 100))
    for i in range(sales):
        db.execute_update("INSERT INTO SALE (Medicine_ID, Quantity, Total_Price, Sale_Date) "
                          "VALUES (?, 1, 1.0, '2026-12-01')", (f"M{i % medicines:05}",))
    db.commit()


def timings(label, action, times):
    result = []
    for i in range(times):
        start = time.perf_counter()
        assert action(i)
        result.append(time.perf_counter() - start)
    print(f"{label}: mean {statistics.mean(result):.4f}s, worst {max(result):.4f}s")
    return sorted(result)


def report_time(perf, kind, rows, sales=0):
    db, c = perf
    seed_bulk(db, sales=sales)
    start = time.perf_counter()
    data = c.reports.generate(kind).data
    elapsed = time.perf_counter() - start
    print(f"{kind} report, {rows} rows: {elapsed:.4f}s")
    assert len(data["rows"]) == rows
    return elapsed


def test_PT_01_login(perf):
    _, c = perf
    t = timings("login", lambda i: c.auth.login("pharma", "pharma123"), 10)
    assert statistics.mean(t) < 1


def test_PT_02_search_10000_medicines(perf):
    db, c = perf
    seed_bulk(db)
    t = timings("search", lambda i: c.medicine.search_medicine(f"Medicine {i * 37}"), 30)
    assert statistics.mean(t) < 1 and t[-1] < 1


def test_PT_03_record_sale(perf):
    _, c = perf
    add(c, qty=1000)
    t = timings("sale", lambda i: c.sales.record_sale("M001", 1), 200)
    assert statistics.mean(t) < 2 and t[int(len(t) * 0.95)] < 2


def test_PT_04_add_1000_medicines(perf):
    _, c = perf
    assert statistics.mean(timings("add", lambda i: add(c, f"A{i}"), 1000)) < 2


def test_PT_05_stock_report(perf):
    assert report_time(perf, "Stock", 10_000) < 3


def test_PT_06_sales_report(perf):
    assert report_time(perf, "Sales", 20_000, sales=20_000) < 3


def test_PT_07_low_stock_report(perf):
    assert report_time(perf, "Low stock", 1429) < 1


def test_PT_08_concurrent_sales(perf):
    _, c = perf
    add(c)
    results = []

    def worker():
        for _ in range(20):
            results.append(c.sales.record_sale("M001", 1).ok)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.perf_counter() - start
    print(f"160 concurrent attempts: {elapsed:.4f}s")
    assert results.count(True) == 100 and elapsed < 20


def test_PT_09_report_memory(perf):
    db, c = perf
    seed_bulk(db, sales=20_000)
    tracemalloc.start()
    format_report(c.reports.sales_report().data)
    peak = tracemalloc.get_traced_memory()[1] / 1024 / 1024
    tracemalloc.stop()
    print(f"peak memory, 20,000-row report: {peak:.1f} MB")
    assert peak < 150


def test_PT_10_database_startup(perf):
    db, _ = perf
    start = time.perf_counter()
    DatabaseManager(db.path).close()
    elapsed = time.perf_counter() - start
    print(f"start-up: {elapsed:.4f}s")
    assert elapsed < 1
