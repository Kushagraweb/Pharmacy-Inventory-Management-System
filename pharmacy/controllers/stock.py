from ..models import Result, whole_number
from .base import Controller, requires

class StockController(Controller):
    def __init__(self, db, auth, medicines):
        super().__init__(db, auth)
        self.medicines = medicines

    @requires("stock")
    def add_stock(self, med_id, amount):
        med, qty = self.medicines.get_medicine(med_id), whole_number(amount)
        if med is None:
            return Result(False, "Record not found")
        if qty is None:
            return Result(False, "Quantity must be a whole number")
        if qty <= 0:
            return Result(False, "Quantity must be greater than zero")
        self.db.execute_update("UPDATE MEDICINE SET Quantity = Quantity + ? WHERE Medicine_ID = ?",
                               (qty, med.id))
        return Result(True, "Stock added", self.medicines.get_medicine(med.id))

    @requires("stock")
    def update_stock(self, med_id, new_qty):
        med, qty = self.medicines.get_medicine(med_id), whole_number(new_qty)
        if med is None:
            return Result(False, "Record not found")
        if qty is None:
            return Result(False, "Quantity must be a whole number")
        if qty < 0:
            return Result(False, "Quantity cannot be negative")
        self.db.execute_update("UPDATE MEDICINE SET Quantity = ? WHERE Medicine_ID = ?",
                               (qty, med.id))
        med.quantity = qty
        return Result(True, "Low stock" if med.is_low_stock() else "OK", med)

    def check_availability(self, med_id, quantity):
        med, qty = self.medicines.get_medicine(med_id), whole_number(quantity)
        return bool(med and qty and 0 < qty <= med.quantity)

    @requires("stock")
    def reduce_stock(self, med_id, quantity):
        qty = whole_number(quantity)
        if qty is None or qty <= 0:
            return Result(False, "Invalid quantity")
        count = self.db.execute_update(
            "UPDATE MEDICINE SET Quantity = Quantity - ? WHERE Medicine_ID = ? AND Quantity >= ?",
            (qty, med_id, qty))
        return Result(True) if count else Result(False, "Insufficient stock")

    @requires("stock_view")
    def view_stock(self):
        return Result(True, data=self.medicines.all())

    @requires("stock_view")
    def get_low_stock_list(self):
        return Result(True, data=[m for m in self.medicines.all() if m.is_low_stock()])
