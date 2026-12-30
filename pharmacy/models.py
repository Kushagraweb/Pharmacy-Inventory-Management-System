import math
from dataclasses import dataclass, astuple
from datetime import date

@dataclass
class Result:
    ok: bool
    message: str = ""
    data: object = None

    def __bool__(self):
        return self.ok

def whole_number(value):
    try:
        return int(str(value).strip())
    except ValueError:
        return None

def calculate_total(price, quantity):
    return round(price * quantity, 2)

@dataclass
class Medicine:
    id: str
    name: str
    price: float
    quantity: int
    expiry: str
    min_stock: int = 10

    @classmethod
    def from_input(cls, id, name, price, quantity, expiry, min_stock=""):
        """Return (medicine, None) or (None, error)."""
        id, name = str(id or "").strip(), str(name or "").strip()
        if not id:
            return None, "Medicine ID is required"
        if len(id) > 20:
            return None, "Medicine ID must be at most 20 characters"
        if not name:
            return None, "Medicine name is required"
        try:
            price = float(price)
        except (TypeError, ValueError):
            return None, "Price must be a number"
        if not math.isfinite(price):
            return None, "Price must be a number"
        if round(price, 2) <= 0:
            return None, "Price must be greater than zero"
        quantity = whole_number(quantity)
        if quantity is None:
            return None, "Quantity must be a whole number"
        if quantity < 0:
            return None, "Quantity cannot be negative"
        try:
            expiry = date.fromisoformat(str(expiry).strip()).isoformat()
        except ValueError:
            return None, "Expiry date must be a valid date (YYYY-MM-DD)"
        low = 10 if str(min_stock).strip() == "" else whole_number(min_stock)
        if low is None or low < 0:
            return None, "Minimum stock level must be 0 or more"
        return cls(id, name, round(price, 2), quantity, expiry, low), None

    def row(self):
        return astuple(self)

    def is_expired(self, today=None):
        return date.fromisoformat(self.expiry) < (today or date.today())

    def is_low_stock(self):
        return self.quantity < self.min_stock

    def status(self, today=None):
        if self.is_expired(today):
            return "Expired"
        return "Low stock" if self.is_low_stock() else "OK"

@dataclass
class Supplier:
    id: str
    name: str
    contact: str

    @classmethod
    def from_input(cls, id, name, contact):
        values = [str(v or "").strip() for v in (id, name, contact)]
        for value, label in zip(values, ("Supplier ID", "Supplier name", "Contact")):
            if not value:
                return None, f"{label} is required"
        return cls(*values), None
