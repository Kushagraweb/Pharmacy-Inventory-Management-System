"""Integration tests: roles, workflows and the sequence diagrams."""
import ast
import threading
from pathlib import Path

from conftest import add, count, fail_on, login, make_db, stock_of
from main import seed
from pharmacy.controllers import build
from pharmacy.db import DatabaseManager
from pharmacy.models import Medicine, Result

ROOT = Path(__file__).resolve().parent.parent


def one_call_per_module(c):
    return {
        "medicines": c.medicine.search_medicine(),
        "stock_view": c.stock.view_stock(),
        "stock": c.stock.update_stock("M001", 5),
        "suppliers": c.supplier.list_suppliers(),
        "sales": c.sales.record_sale("M001", 1),
        "reports": c.reports.stock_report(),
    }


def check_role(c, user, refused):
    login(c, user)
    add(c)
    for name, result in one_call_per_module(c).items():
        assert bool(result) != (name in refused), name
        if name in refused:
            assert result.message == "Access denied"


def test_IT_01_admin_access(c):
    check_role(c, "admin", {"stock", "sales"})


def test_IT_02_pharmacist_access(c):
    check_role(c, "pharma", {"suppliers"})


def test_IT_03_nothing_works_before_login(c):
    results = list(one_call_per_module(c).values()) + [
        add(c),
        c.medicine.update_medicine("M001", "a", 1, "2030-01-01"),
        c.medicine.delete_medicine("M001"),
        c.stock.add_stock("M001", 1),
        c.stock.reduce_stock("M001", 1),
        c.stock.get_low_stock_list(),
        c.supplier.add_supplier("S1", "a", "b"),
        c.supplier.update_supplier("S1", "a", "b"),
        c.supplier.delete_supplier("S1"),
        c.supplier.view_supplier("S1"),
        c.reports.sales_report(),
        c.reports.low_stock_report(),
    ]
    assert {r.message for r in results} == {"Please log in first"}


def test_IT_04_switching_user(c):
    login(c)
    assert not c.supplier.list_suppliers()
    c.auth.logout()
    login(c, "admin")
    assert c.supplier.list_suppliers()


def test_IT_05_working_day(ph):
    add(ph, qty=5)
    ph.stock.add_stock("M001", 10)
    assert ph.sales.record_sale("M001", 8)
    assert ph.reports.stock_report().data["rows"][0][2] == 7
    assert "20.00" in ph.reports.sales_report().data["summary"]
    assert ph.reports.low_stock_report().data["rows"][0][0] == "M001"


def test_IT_06_new_price_used_by_next_sale(one):
    first = one.sales.record_sale("M001", 1).data
    one.medicine.update_medicine("M001", "Paracetamol", 4.0, "2030-01-01")
    assert (first, one.sales.record_sale("M001", 1).data) == (2.5, 4.0)


def test_IT_07_sale_triggers_low_stock(ph):
    add(ph, qty=12)
    ph.sales.record_sale("M001", 3)
    assert [m.id for m in ph.stock.get_low_stock_list().data] == ["M001"]
    assert ph.reports.low_stock_report().data["rows"][0][0] == "M001"


def test_IT_08_atomic_then_retry(one, db, monkeypatch):
    fail_on(monkeypatch, db, "UPDATE MEDICINE")
    assert not one.sales.record_sale("M001", 5)
    assert count(db, "SALE") == 0 and stock_of(one) == 100
    monkeypatch.undo()
    assert one.sales.record_sale("M001", 5) and stock_of(one) == 95


def test_IT_09_stock_is_conserved(one, db):
    for qty in (1, 7, 200, 13, 0, 25, 40, 30, 5, 2):
        one.sales.record_sale("M001", qty)
    sold = db.execute_query("SELECT SUM(Quantity) AS n FROM SALE")[0]["n"]
    assert sold + stock_of(one) == 100


def test_IT_10_delete_only_unsold(one):
    add(one, "M002")
    one.sales.record_sale("M002", 1)
    assert one.medicine.delete_medicine("M001")
    assert not one.medicine.delete_medicine("M002")


def test_IT_11_data_persists(tmp_path):
    path = str(tmp_path / "p.db")
    database = make_db(path)
    c = login(build(database), "admin")
    add(c)
    c.supplier.add_supplier("S1", "Acme", "555")
    login(c).sales.record_sale("M001", 1)
    database.close()
    database = make_db(path)
    tables = ("MEDICINE", "SUPPLIER", "USER", "SALE")
    assert [count(database, t) for t in tables] == [1, 1, 2, 1]


def test_IT_12_record_sale_call_order(one, db, monkeypatch):
    calls = []

    def spy(owner, name):
        real = getattr(owner, name)

        def wrapper(*args):
            calls.append(args[0].split()[0] if name == "execute_update" else name)
            return real(*args)

        monkeypatch.setattr(owner, name, wrapper)

    spy(one.medicine, "get_medicine")
    spy(one.stock, "check_availability")
    spy(db, "execute_update")
    spy(one.stock, "reduce_stock")
    spy(db, "commit")
    assert one.sales.record_sale("M001", 1)
    order = [x for i, x in enumerate(calls) if x not in calls[:i]]
    assert order == ["get_medicine", "check_availability", "INSERT", "reduce_stock", "UPDATE", "commit"]


def test_IT_13_login_is_one_parameterised_lookup(c, db, monkeypatch):
    seen = []
    real = db.execute_query
    monkeypatch.setattr(db, "execute_query",
                        lambda sql, params=(): seen.append((sql, params)) or real(sql, params))
    login(c, "admin")
    [(sql, params)] = seen
    assert "FROM USER" in sql and "?" in sql and "admin" not in sql and params == ("admin",)


def test_IT_14_report_reuses_low_stock_rule(ph, monkeypatch):
    fake = Medicine("Z1", "Fake", 1.0, 999, "2030-01-01")
    monkeypatch.setattr(ph.stock, "get_low_stock_list", lambda: Result(True, data=[fake]))
    assert ph.reports.low_stock_report().data["rows"][0][0] == "Z1"


def test_IT_15_sql_only_in_db_layer():
    for path in [ROOT / "main.py", *(ROOT / "pharmacy").rglob("*.py")]:
        if path.name != "db.py":
            text = path.read_text()
            assert "import sqlite3" not in text and ".cursor(" not in text, path


def test_IT_16_no_sql_string_building():
    checked = 0
    for path in (ROOT / "pharmacy" / "controllers").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "").startswith("execute_"):
                sql = node.args[0]
                assert isinstance(sql, ast.Constant), f"{path.name}:{node.lineno}"
                assert len(node.args) == 1 or "?" in sql.value, f"{path.name}:{node.lineno}"
                checked += 1
    assert checked >= 10


def test_IT_17_seeding_is_idempotent(tmp_path):
    database = DatabaseManager(str(tmp_path / "s.db"))
    seed(database, True)
    first = [count(database, t) for t in ("USER", "MEDICINE")]
    seed(database, True)
    assert first == [2, 3] == [count(database, t) for t in ("USER", "MEDICINE")]


def test_IT_18_concurrent_sales_never_oversell(tmp_path):
    database = make_db(str(tmp_path / "c.db"))
    c = login(build(database))
    add(c)
    results = []

    def worker():
        for _ in range(20):
            results.append(c.sales.record_sale("M001", 1).ok)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(results) == 160 and results.count(True) == 100
    assert stock_of(c) == 0 and count(database, "SALE") == 100
