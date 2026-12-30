"""Functional tests: SRS requirements FR-01 to FR-31 and the non-functional rules."""
from datetime import date

import pytest

from conftest import add, count, fail_on, login, stock_of
from pharmacy.controllers.reports import format_report
from pharmacy.db import IntegrityViolation


@pytest.fixture
def sup(admin):
    admin.supplier.add_supplier("S1", "Acme", "555")
    return admin


def ids(c, keyword=""):
    return [m.id for m in c.medicine.search_medicine(keyword).data]


def names(c):
    return [s.name for s in c.supplier.list_suppliers().data]


def sale_row(db):
    return db.execute_query("SELECT * FROM SALE")[0]


def report(c, kind):
    return c.reports.generate(kind).data


def test_FT_FR01_enter_credentials(c):
    assert c.auth.login("admin", "admin123")


def test_FT_FR02_credentials_validated(c):
    attempts = (("admin", "admin123"), ("admin", "bad"), ("ghost", "x"))
    assert [bool(c.auth.login(*a)) for a in attempts] == [True, False, False]


def test_FT_FR03_role_permitted_features(c):
    features = ("medicines", "stock", "suppliers", "sales", "reports")
    roles = [c.auth.login(u, u + "123").data for u in ("admin", "pharma")]
    menus = [{f for f in features if c.auth.has_permission(role, f)} for role in roles]
    assert menus[0] != menus[1]


def test_FT_FR04_invalid_credentials_message(c):
    r = c.auth.login("admin", "wrong")
    assert r.message == "Invalid username or password" and c.auth.current_user is None


def test_FT_FR05_add_medicine(one):
    assert ids(one, "M001") == ["M001"]


def test_FT_FR06_update_medicine(one):
    one.medicine.update_medicine("M001", "Crocin", 3, "2030-01-01")
    m = one.medicine.get_medicine("M001")
    assert (m.name, m.price) == ("Crocin", 3.0)


def test_FT_FR07_delete_medicine(one):
    one.medicine.delete_medicine("M001")
    assert ids(one) == []


def test_FT_FR08_search_medicine(one):
    add(one, "X9", "Amoxicillin")
    assert ids(one, "parac") == ["M001"] and ids(one, "x9") == ["X9"]


def test_FT_FR09_five_fields_stored(ph):
    add(ph, "M7", "Dolo", 12.5, 30, "2029-05-01")
    m = ph.medicine.get_medicine("M7")
    assert (m.id, m.name, m.price, m.quantity, m.expiry) == ("M7", "Dolo", 12.5, 30, "2029-05-01")


def test_FT_FR10_invalid_medicine_rejected(ph, db):
    bad = [dict(med_id=""), dict(name=""), dict(price="abc"), dict(price=0),
           dict(qty="1.5"), dict(qty=-1), dict(expiry="soon"), dict(low=-1)]
    assert not any(add(ph, **fields) for fields in bad) and count(db, "MEDICINE") == 0


def test_FT_FR11_add_stock(ph):
    add(ph, qty=60)
    ph.stock.add_stock("M001", 40)
    assert stock_of(ph) == 100


def test_FT_FR12_update_stock(one):
    one.stock.update_stock("M001", 25)
    assert stock_of(one) == 25


def test_FT_FR13_view_stock_both_roles(one):
    assert one.stock.view_stock().data[0].quantity == 100
    assert login(one, "admin").stock.view_stock().data[0].quantity == 100


def test_FT_FR14_own_minimum_level(ph):
    add(ph, "A", qty=20, low=30)
    add(ph, "B", qty=20, low=10)
    add(ph, "C", qty=5, low=5)
    assert [m.id for m in ph.stock.get_low_stock_list().data] == ["A"]


def test_FT_FR15_never_negative(one, db):
    assert not one.stock.update_stock("M001", -1)
    assert not one.sales.record_sale("M001", 101)
    with pytest.raises(IntegrityViolation):
        db.execute_update("UPDATE MEDICINE SET Quantity = -1")
    assert stock_of(one) == 100


def test_FT_FR16_add_supplier(sup):
    assert names(sup) == ["Acme"]


def test_FT_FR17_update_supplier(sup):
    sup.supplier.update_supplier("S1", "Acme", "999")
    assert sup.supplier.view_supplier("S1").data.contact == "999"


def test_FT_FR18_delete_supplier(sup):
    sup.supplier.delete_supplier("S1")
    assert names(sup) == []


def test_FT_FR19_view_supplier(sup):
    s = sup.supplier.view_supplier("S1").data
    assert (s.id, s.name, s.contact) == ("S1", "Acme", "555")


def test_FT_FR20_supplier_fields_stored(sup, db):
    stored = db.execute_query("SELECT * FROM SUPPLIER")[0]
    assert stored == {"Supplier_ID": "S1", "Name": "Acme", "Contact": "555"}
    assert not sup.supplier.add_supplier("S2", "NoPhone", "")


def test_FT_FR21_select_medicine(one, db):
    assert one.sales.record_sale("M001", 1) and sale_row(db)["Medicine_ID"] == "M001"


def test_FT_FR22_enter_quantity(one, db):
    assert one.sales.record_sale("M001", "7") and sale_row(db)["Quantity"] == 7


def test_FT_FR23_availability_checked(one, db):
    one.sales.record_sale("M001", 999)
    assert count(db, "SALE") == 0


def test_FT_FR24_total_price(ph):
    add(ph, price=12.75)
    assert ph.sales.record_sale("M001", 6).data == 76.50


def test_FT_FR25_sale_recorded(one, db):
    one.sales.record_sale("M001", 2)
    row = sale_row(db)
    stored = (row["Medicine_ID"], row["Quantity"], row["Total_Price"], row["Sale_Date"])
    assert stored == ("M001", 2, 5.0, date.today().isoformat())


def test_FT_FR26_stock_updated(one):
    one.sales.record_sale("M001", 30)
    assert stock_of(one) == 70


def test_FT_FR27_insufficient_stock(one):
    assert one.sales.record_sale("M001", 101).message == "Insufficient stock"


def test_FT_FR28_stock_report(one):
    data = report(one, "Stock")
    assert data["rows"][0][2:] == (100, "2030-01-01", "OK")
    assert "Paracetamol" in format_report(data)


def test_FT_FR29_sales_report(one):
    one.sales.record_sale("M001", 4)
    assert report(one, "Sales")["rows"] == [(date.today().isoformat(), "Paracetamol", 4, 10.0)]


def test_FT_FR30_low_stock_report(ph):
    add(ph, "LOW", qty=1)
    add(ph, "FINE")
    assert [r[0] for r in report(ph, "Low stock")["rows"]] == ["LOW"]


def test_FT_FR31_reports_use_current_data(one):
    assert report(one, "Sales")["rows"] == []
    one.sales.record_sale("M001", 10)
    assert report(one, "Stock")["rows"][0][2] == 90
    assert len(report(one, "Sales")["rows"]) == 1


def test_FT_NFR01_expired_identified(ph):
    add(ph, expiry="2020-01-01")
    assert report(ph, "Stock")["rows"][0][-1] == "Expired"


def test_FT_NFR02_bad_input_not_stored(ph, db):
    add(ph, price=-1)
    login(ph, "admin").supplier.add_supplier("S1", "", "1")
    assert (count(db, "MEDICINE"), count(db, "SUPPLIER")) == (0, 0)


def test_FT_NFR03_passwords_hashed(db):
    for row in db.execute_query("SELECT Password FROM USER"):
        stored = row["Password"]
        assert stored.startswith("pbkdf2_sha256$")
        assert "admin123" not in stored and "pharma123" not in stored


def test_FT_NFR04_role_based_access(one):
    assert not login(one, "admin").stock.update_stock("M001", 1)
    assert not one.sales.record_sale("M001", 1)
    assert not login(one).supplier.add_supplier("S1", "a", "b")


def test_FT_NFR05_sale_needs_medicine_and_quantity(one, db):
    for args in (("", 1), ("NOPE", 1), ("M001", ""), ("M001", 0)):
        assert not one.sales.record_sale(*args)
    assert count(db, "SALE") == 0


def test_FT_NFR06_sale_is_all_or_nothing(one, db, monkeypatch):
    fail_on(monkeypatch, db, "UPDATE MEDICINE")
    assert not one.sales.record_sale("M001", 1)
    assert count(db, "SALE") == 0
