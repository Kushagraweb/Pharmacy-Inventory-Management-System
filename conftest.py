import pytest

from pharmacy.controllers import build
from pharmacy.db import DatabaseError, DatabaseManager
from pharmacy.security import hash_password

# Test accounts: the password is always the username followed by "123".
USERS = [("admin", hash_password("admin123"), "Admin"),
         ("pharma", hash_password("pharma123"), "Pharmacist")]


def make_db(path=":memory:"):
    db = DatabaseManager(path)
    if not db.execute_query("SELECT 1 FROM USER"):
        for user in USERS:
            db.execute_update("INSERT INTO USER (Username, Password, Role) VALUES (?, ?, ?)", user)
    return db


def login(c, user="pharma"):
    assert c.auth.login(user, user + "123")
    return c


def add(c, med_id="M001", name="Paracetamol", price=2.5, qty=100, expiry="2030-01-01", low=10):
    return c.medicine.add_medicine(med_id, name, price, qty, expiry, low)


def stock_of(c, med_id="M001"):
    return c.medicine.get_medicine(med_id).quantity


def count(db, table):
    return db.execute_query(f"SELECT COUNT(*) AS n FROM {table}")[0]["n"]


def fail_on(monkeypatch, db, prefix):
    """Make statements starting with `prefix` raise, as a disk error would."""
    real = db.execute_update

    def broken(sql, params=()):
        if sql.startswith(prefix):
            raise DatabaseError("injected failure")
        return real(sql, params)

    monkeypatch.setattr(db, "execute_update", broken)


@pytest.fixture
def db():
    database = make_db()
    yield database
    database.close()


@pytest.fixture
def c(db):
    return build(db)


@pytest.fixture
def admin(c):
    return login(c, "admin")


@pytest.fixture
def ph(c):
    return login(c)


@pytest.fixture
def one(ph):
    """Pharmacist session with one medicine: M001, price 2.50, quantity 100."""
    add(ph)
    return ph
