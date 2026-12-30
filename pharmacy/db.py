"""M7: the only module that touches sqlite3."""
import sqlite3, threading

class DatabaseError(Exception):
    pass

class IntegrityViolation(DatabaseError):
    pass

SCHEMA = """
CREATE TABLE IF NOT EXISTS USER(User_ID INTEGER PRIMARY KEY, Username TEXT UNIQUE NOT NULL,
  Password TEXT NOT NULL, Role TEXT NOT NULL CHECK(Role IN ('Admin','Pharmacist')));
CREATE TABLE IF NOT EXISTS MEDICINE(Medicine_ID TEXT PRIMARY KEY, Name TEXT NOT NULL,
  Price REAL NOT NULL CHECK(Price > 0), Quantity INTEGER NOT NULL CHECK(Quantity >= 0),
  Expiry_Date TEXT NOT NULL, Min_Stock_Level INTEGER NOT NULL DEFAULT 10 CHECK(Min_Stock_Level >= 0));
CREATE TABLE IF NOT EXISTS SUPPLIER(Supplier_ID TEXT PRIMARY KEY, Name TEXT NOT NULL, Contact TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS SALE(Sale_ID INTEGER PRIMARY KEY,
  Medicine_ID TEXT NOT NULL REFERENCES MEDICINE(Medicine_ID),
  Quantity INTEGER NOT NULL CHECK(Quantity > 0), Total_Price REAL NOT NULL, Sale_Date TEXT NOT NULL);
"""

class DatabaseManager:
    def __init__(self, path="pharmacy.db"):
        self.path = path
        self.lock = threading.RLock()
        self.in_transaction = False
        self.connect()

    def connect(self):
        self.conn = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def _run(self, sql, params=()):
        try:
            return self.conn.execute(sql, params)
        except sqlite3.IntegrityError as e:
            raise IntegrityViolation(str(e)) from e
        except sqlite3.Error as e:
            raise DatabaseError(str(e)) from e

    def execute_query(self, sql, params=()):
        with self.lock:
            return [dict(r) for r in self._run(sql, params).fetchall()]

    def execute_update(self, sql, params=()):
        with self.lock:
            return self._run(sql, params).rowcount

    def begin_transaction(self):
        self.lock.acquire()
        try:
            if self.in_transaction:
                raise DatabaseError("Transaction already open")
            self._run("BEGIN IMMEDIATE")
        except DatabaseError:
            self.lock.release()
            raise
        self.in_transaction = True

    def commit(self):
        if not self.in_transaction:
            raise DatabaseError("No transaction to commit")
        self._run("COMMIT")
        self._end()

    def rollback(self):
        if self.in_transaction:
            self._run("ROLLBACK")
            self._end()

    def _end(self):
        self.in_transaction = False
        self.lock.release()

    def close(self):
        self.conn.close()
