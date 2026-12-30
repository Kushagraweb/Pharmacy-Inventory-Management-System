"""Unit tests: controllers, reports and the database layer."""
import csv
from datetime import date
from types import SimpleNamespace

import pytest

from conftest import add, count, fail_on, stock_of
from pharmacy.controllers.reports import export_csv, format_report
from pharmacy.controllers.sales import SalesController
from pharmacy.db import DatabaseError, IntegrityViolation
from pharmacy.models import Medicine, calculate_total

NOT_FOUND = "Record not found"
DUPLICATE = "A record with this ID already exists"


@pytest.fixture
def two(one):
    add(one, "M002", "Amoxicillin")
    return one


def found(c, keyword):
    return [m.id for m in c.medicine.search_medicine(keyword).data]


def supplier(c, sid="S001", name="Acme", contact="555"):
    return c.supplier.add_supplier(sid, name, contact)


def sell(c, qty, med_id="M001"):
    return c.sales.record_sale(med_id, qty)


def test_UT_MC_01_add(ph):
    assert add(ph) and stock_of(ph) == 100


def test_UT_MC_02_duplicate(one):
    assert add(one).message == DUPLICATE


def test_UT_MC_03_invalid_not_stored(ph, db):
    assert not add(ph, price=-1) and count(db, "MEDICINE") == 0


def test_UT_MC_04_update(one):
    assert one.medicine.update_medicine("M001", "Crocin", 3, "2031-01-01", 5)
    m = one.medicine.get_medicine("M001")
    assert (m.name, m.price, m.expiry, m.min_stock, m.quantity) == ("Crocin", 3.0, "2031-01-01", 5, 100)


def test_UT_MC_05_update_missing(ph):
    assert ph.medicine.update_medicine("NOPE", "x", 1, "2030-01-01").message == NOT_FOUND


def test_UT_MC_06_invalid_update(one):
    assert not one.medicine.update_medicine("M001", "Crocin", 0, "2030-01-01")
    assert one.medicine.get_medicine("M001").name == "Paracetamol"


def test_UT_MC_07_delete(one):
    assert one.medicine.delete_medicine("M001")
    assert one.medicine.get_medicine("M001") is None


def test_UT_MC_08_delete_missing(ph):
    assert ph.medicine.delete_medicine("NOPE").message == NOT_FOUND


def test_UT_MC_09_delete_sold(one):
    sell(one, 1)
    message = one.medicine.delete_medicine("M001").message
    assert message == "Cannot delete a medicine that has sales records"


def test_UT_MC_10_search_by_name(two):
    assert found(two, "PARA") == ["M001"]


def test_UT_MC_11_search_by_id(two):
    assert found(two, "M002") == ["M002"]


def test_UT_MC_12_blank_search(two):
    assert len(found(two, "")) == 2


def test_UT_MC_13_no_match(two):
    r = two.medicine.search_medicine("zzz")
    assert r and r.data == []


def test_UT_MC_14_wildcards_are_literal(two):
    assert found(two, "%") == [] and found(two, "_") == []


def test_UT_MC_15_sql_injection(two, db):
    assert two.medicine.search_medicine("'; DROP TABLE MEDICINE; --")
    assert count(db, "MEDICINE") == 2


def test_UT_MC_16_get_blank_or_unknown(two):
    assert all(two.medicine.get_medicine(x) is None for x in ("", None, "NOPE"))


def test_UT_STK_01_above_minimum(one):
    assert one.stock.update_stock("M001", 50).message == "OK"


def test_UT_STK_02_below_minimum(one):
    r = one.stock.update_stock("M001", 9)
    assert r and r.message == "Low stock"


def test_UT_STK_03_at_minimum(one):
    assert one.stock.update_stock("M001", 10).message == "OK"


def test_UT_STK_04_negative(one):
    assert one.stock.update_stock("M001", -1).message == "Quantity cannot be negative"
    assert stock_of(one) == 100


def test_UT_STK_05_zero(one):
    r = one.stock.update_stock("M001", 0)
    assert r and r.message == "Low stock" and stock_of(one) == 0


def test_UT_STK_06_unknown_medicine(ph):
    assert ph.stock.update_stock("NOPE", 1).message == NOT_FOUND


def test_UT_STK_07_not_whole(one):
    for value in ("abc", "2.5"):
        assert one.stock.update_stock("M001", value).message == "Quantity must be a whole number"


def test_UT_STK_08_add_stock(one):
    assert one.stock.add_stock("M001", 25) and stock_of(one) == 125


def test_UT_STK_09_add_non_positive(one):
    for value in (0, -5):
        assert "greater than zero" in one.stock.add_stock("M001", value).message
    assert stock_of(one) == 100


def test_UT_STK_10_availability(one):
    assert [one.stock.check_availability("M001", n) for n in (99, 100, 101)] == [True, True, False]


def test_UT_STK_11_availability_invalid(one):
    check = one.stock.check_availability
    assert not check("NOPE", 1) and not check("M001", 0) and not check("M001", "x")


def test_UT_STK_12_reduce(one):
    assert one.stock.reduce_stock("M001", 30) and stock_of(one) == 70


def test_UT_STK_13_reduce_too_much(one):
    assert one.stock.reduce_stock("M001", 101).message == "Insufficient stock"
    assert stock_of(one) == 100


def test_UT_STK_14_view_stock(two):
    assert [m.quantity for m in two.stock.view_stock().data] == [100, 100]


def test_UT_STK_15_low_stock_list(ph):
    for i, qty in enumerate((9, 10, 11)):
        add(ph, f"M{i}", qty=qty)
    assert [m.id for m in ph.stock.get_low_stock_list().data] == ["M0"]


def test_UT_SUP_01_add(admin):
    assert supplier(admin) and admin.supplier.view_supplier("S001").data.name == "Acme"


def test_UT_SUP_02_duplicate(admin):
    supplier(admin)
    assert supplier(admin).message == DUPLICATE


def test_UT_SUP_03_invalid(admin, db):
    assert not supplier(admin, name="") and count(db, "SUPPLIER") == 0


def test_UT_SUP_04_update(admin):
    supplier(admin)
    assert admin.supplier.update_supplier("S001", "Zen", "999")
    s = admin.supplier.view_supplier("S001").data
    assert (s.name, s.contact) == ("Zen", "999")


def test_UT_SUP_05_update_unknown(admin):
    assert admin.supplier.update_supplier("NOPE", "a", "b").message == NOT_FOUND


def test_UT_SUP_06_delete(admin, db):
    supplier(admin)
    assert admin.supplier.delete_supplier("S001") and count(db, "SUPPLIER") == 0


def test_UT_SUP_07_delete_unknown(admin):
    assert admin.supplier.delete_supplier("NOPE").message == NOT_FOUND


def test_UT_SUP_08_view_unknown(admin):
    assert admin.supplier.view_supplier("NOPE").message == NOT_FOUND


def test_UT_SUP_09_list(admin):
    supplier(admin)
    supplier(admin, "S002", "Zen")
    assert len(admin.supplier.list_suppliers().data) == 2


def test_UT_SAL_T1_total():
    assert calculate_total(2.50, 4) == 10.0


def test_UT_SAL_T2_total_rounded():
    assert calculate_total(0.10, 3) == 0.3


def test_UT_SAL_01_unknown_medicine(ph):
    assert sell(ph, 1, "NOPE").message == "Invalid medicine"


def test_UT_SAL_02_bad_quantity(one):
    for qty in (0, -1, "x", 1.5):
        assert sell(one, qty).message == "Invalid quantity"


def test_UT_SAL_03_more_than_stock(one, db):
    assert sell(one, 101).message == "Insufficient stock"
    assert count(db, "SALE") == 0 and stock_of(one) == 100


def test_UT_SAL_04_success(one, db):
    assert sell(one, 4).data == 10.0
    assert stock_of(one) == 96 and count(db, "SALE") == 1


def test_UT_SAL_05_exact_stock(one):
    assert sell(one, 100) and stock_of(one) == 0


def test_UT_SAL_06_one_too_many(one):
    sell(one, 100)
    assert sell(one, 1).message == "Insufficient stock"


def test_UT_SAL_07_sale_date(one, db):
    one.sales.today_fn = lambda: date(2026, 12, 14)
    sell(one, 1)
    assert db.execute_query("SELECT Sale_Date FROM SALE")[0]["Sale_Date"] == "2026-12-14"


def assert_rolled_back(c, db, monkeypatch, prefix, message):
    fail_on(monkeypatch, db, prefix)
    assert sell(c, 5).message == message
    assert count(db, "SALE") == 0 and stock_of(c) == 100 and not db.in_transaction


def test_UT_SAL_08_saving_sale_fails(one, db, monkeypatch):
    assert_rolled_back(one, db, monkeypatch, "INSERT INTO SALE", "Sale failed")


def test_UT_SAL_09_stock_update_fails(one, db, monkeypatch):
    assert_rolled_back(one, db, monkeypatch, "UPDATE MEDICINE", "Stock update failed")


def test_UT_SAL_10_total_rounded_in_sale(ph):
    add(ph, price=0.10)
    assert sell(ph, 3).data == 0.30


def test_UT_SAL_11_stubbed_modules():
    begun = []
    auth = SimpleNamespace(check_access=lambda feature: None)
    medicines = SimpleNamespace(get_medicine=lambda i: Medicine(i, "x", 1.0, 0, "2030-01-01"))
    stock = SimpleNamespace(check_availability=lambda i, q: False)
    database = SimpleNamespace(begin_transaction=lambda: begun.append(1))
    sales = SalesController(database, auth, medicines, stock)
    assert sales.record_sale("M001", 1).message == "Insufficient stock" and not begun


def test_UT_REP_01_stock_report(ph):
    add(ph)
    add(ph, "M002", "Old", expiry="2020-01-01")
    add(ph, "M003", "Few", qty=1)
    rows = ph.reports.stock_report().data["rows"]
    assert sorted(r[-1] for r in rows) == ["Expired", "Low stock", "OK"]


def test_UT_REP_02_sales_report(one):
    sell(one, 2)
    sell(one, 5)
    report = one.reports.sales_report().data
    assert [r[1] for r in report["rows"]] == ["Paracetamol", "Paracetamol"]
    assert "17.50" in report["summary"]


def test_UT_REP_03_low_stock_report(ph):
    add(ph, "M001", qty=3)
    add(ph, "M002", qty=50)
    assert [r[0] for r in ph.reports.low_stock_report().data["rows"]] == ["M001"]


def test_UT_REP_04_reflects_current_data(one):
    before = one.reports.stock_report().data["rows"]
    one.stock.update_stock("M001", 5)
    assert one.reports.stock_report().data["rows"] != before


def test_UT_REP_05_empty_reports(ph):
    for kind in ("Stock", "Sales", "Low stock"):
        data = ph.reports.generate(kind).data
        assert data["rows"] == [] and "(no records)" in format_report(data)


def test_UT_REP_06_text_format(one):
    text = format_report(one.reports.stock_report().data)
    title, _, header, rule, row, _, summary = text.split("\n")
    assert title == "Stock Report" and header.startswith("ID") and set(rule) == {"-"}
    assert row.startswith("M001") and summary == "1 medicines"


def test_UT_REP_07_csv_export(ph, tmp_path):
    add(ph, name='=HYPERLINK("x")')
    path = tmp_path / "stock.csv"
    export_csv(ph.reports.stock_report().data, path)
    with path.open(newline="", encoding="utf-8") as f:
        header, row = list(csv.reader(f))
    assert header[0] == "ID" and row[1] == "'=HYPERLINK(\"x\")"


def test_UT_REP_08_unknown_type(ph):
    assert ph.reports.generate("Nonsense").message == "Unknown report type"


def insert_supplier(db):
    db.execute_update("INSERT INTO SUPPLIER VALUES (?, ?, ?)", ("S1", "Acme", "1"))


def test_UT_DB_01_schema(db):
    names = {r["name"] for r in db.execute_query("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"USER", "MEDICINE", "SUPPLIER", "SALE"} <= names


def test_UT_DB_02_commit(db):
    db.begin_transaction()
    insert_supplier(db)
    db.commit()
    assert count(db, "SUPPLIER") == 1


def test_UT_DB_03_rollback(db):
    db.begin_transaction()
    insert_supplier(db)
    db.rollback()
    assert count(db, "SUPPLIER") == 0


def test_UT_DB_04_transaction_misuse(db):
    with pytest.raises(DatabaseError):
        db.commit()
    db.begin_transaction()
    with pytest.raises(DatabaseError):
        db.begin_transaction()
    db.rollback()
    db.rollback()


def test_UT_DB_05_foreign_key(db):
    with pytest.raises(IntegrityViolation):
        db.execute_update("INSERT INTO SALE VALUES (1, 'NOPE', 1, 1.0, '2026-01-01')")


def test_UT_DB_06_check_constraint(db):
    with pytest.raises(IntegrityViolation):
        db.execute_update("INSERT INTO MEDICINE VALUES ('M1', 'x', 1, -1, '2030-01-01', 10)")


def test_UT_DB_07_closed_database(db):
    db.close()
    with pytest.raises(DatabaseError):
        db.execute_query("SELECT 1")
