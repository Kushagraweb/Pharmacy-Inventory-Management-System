"""Unit tests: security, authentication and entities."""
from datetime import date

from pharmacy.models import Medicine, Supplier
from pharmacy.security import hash_password, verify_password

TODAY = date(2026, 12, 14)
GOOD = dict(id="M001", name="Paracetamol", price="2.5", quantity="10", expiry="2030-01-01")


def med(**changes):
    return Medicine.from_input(**{**GOOD, **changes})


def rejects(message, field, *values):
    for value in values:
        medicine, error = med(**{field: value})
        assert medicine is None and message in error, value


def entity(expiry="2030-01-01", quantity=50, minimum=10):
    return Medicine("M001", "Paracetamol", 2.5, quantity, expiry, minimum)


def test_UT_SEC_01_salted_hash():
    stored = hash_password("secret")
    assert stored != "secret" and stored.startswith("pbkdf2_sha256$120000$")


def test_UT_SEC_02_correct_password():
    assert verify_password("secret", hash_password("secret"))


def test_UT_SEC_03_wrong_password():
    assert not verify_password("Secret", hash_password("secret"))


def test_UT_SEC_04_random_salt():
    assert hash_password("secret") != hash_password("secret")


def test_UT_SEC_05_malformed_hash():
    assert not verify_password("x", "garbage") and not verify_password("x", "")


def test_UT_AUTH_01_admin_login(c):
    r = c.auth.login("admin", "admin123")
    assert r and r.data == "Admin" and c.auth.current_user


def test_UT_AUTH_02_pharmacist_login(c):
    r = c.auth.login("pharma", "pharma123")
    assert r and r.data == "Pharmacist"


def test_UT_AUTH_03_empty_username(c):
    for name in ("", "   "):
        assert c.auth.login(name, "x").message == "Username and password are required"


def test_UT_AUTH_04_empty_password(c):
    for password in ("", None):
        assert c.auth.login("admin", password).message == "Username and password are required"


def test_UT_AUTH_05_unknown_user(c):
    assert c.auth.login("ghost", "x").message == "Invalid username or password"


def test_UT_AUTH_06_wrong_password(c):
    assert c.auth.login("admin", "wrong").message == "Invalid username or password"


def test_UT_AUTH_07_no_user_enumeration(c):
    assert c.auth.login("ghost", "x").message == c.auth.login("admin", "x").message


def test_UT_AUTH_08_logout(admin):
    admin.auth.logout()
    assert admin.auth.current_user is None
    assert admin.auth.check_access("medicines") is not None


def test_UT_AUTH_09_permission_matrix(c):
    allowed = {"Admin": {"medicines", "suppliers", "reports"},
               "Pharmacist": {"medicines", "stock", "sales", "reports"}}
    for role, features in allowed.items():
        for feature in ("medicines", "stock", "suppliers", "sales", "reports"):
            assert c.auth.has_permission(role, feature) == (feature in features)


def test_UT_AUTH_10_denied_before_login(c):
    assert c.auth.check_access("medicines").message == "Please log in first"


def test_UT_MED_01_valid_and_normalised():
    m, error = Medicine.from_input("  M001 ", " Paracetamol ", "2.505", "10", "2030-01-01")
    assert error is None
    assert (m.id, m.name, m.price) == ("M001", "Paracetamol", round(2.505, 2))


def test_UT_MED_02_empty_id():
    rejects("Medicine ID is required", "id", "", "   ")


def test_UT_MED_03_empty_name():
    rejects("Medicine name is required", "name", "")


def test_UT_MED_04_price_not_a_number():
    rejects("Price must be a number", "price", "abc", "nan", "inf", None)


def test_UT_MED_05_price_zero():
    rejects("Price must be greater than zero", "price", 0)


def test_UT_MED_06_price_negative():
    rejects("Price must be greater than zero", "price", -5)


def test_UT_MED_07_smallest_price():
    assert med(price=0.01)[1] is None


def test_UT_MED_08_quantity_not_whole():
    rejects("Quantity must be a whole number", "quantity", "5.5", "x", "")


def test_UT_MED_09_quantity_negative():
    rejects("Quantity cannot be negative", "quantity", -1)


def test_UT_MED_10_quantity_zero():
    assert med(quantity=0)[1] is None


def test_UT_MED_11_date_format():
    rejects("valid date", "expiry", "31/12/2030", "", "tomorrow")


def test_UT_MED_12_impossible_date():
    rejects("valid date", "expiry", "2030-02-30")


def test_UT_MED_13_negative_minimum():
    rejects("Minimum stock level", "min_stock", -1)


def test_UT_MED_14_long_id():
    rejects("at most 20 characters", "id", "X" * 21)


def test_UT_MED_15_default_minimum():
    assert med(min_stock="")[0].min_stock == 10


def test_UT_ENT_01_past_expiry():
    assert entity("2026-12-13").is_expired(TODAY)


def test_UT_ENT_02_expires_today():
    assert not entity("2026-12-14").is_expired(TODAY)


def test_UT_ENT_03_future_expiry():
    assert not entity("2030-01-01").is_expired(TODAY)


def test_UT_ENT_04_below_minimum():
    assert entity(quantity=9).is_low_stock()


def test_UT_ENT_05_at_minimum():
    assert not entity(quantity=10).is_low_stock()


def test_UT_ENT_06_above_minimum():
    assert not entity(quantity=11).is_low_stock()


def test_UT_ENT_07_expired_wins():
    assert entity("2020-01-01", quantity=1).status(TODAY) == "Expired"


def test_UT_SUV_01_valid_supplier():
    supplier, error = Supplier.from_input("S1", "Acme", "555-1234")
    assert error is None and supplier.name == "Acme"


def test_UT_SUV_02_blank_fields():
    blanks = (("", "Acme", "555"), ("S1", " ", "555"), ("S1", "Acme", ""))
    errors = {Supplier.from_input(*values)[1] for values in blanks}
    assert len(errors) == 3 and None not in errors
