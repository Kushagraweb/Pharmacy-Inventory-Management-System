from datetime import date
from ..db import DatabaseError
from ..models import Result, calculate_total, whole_number
from .base import Controller, requires

class SalesController(Controller):
    def __init__(self, db, auth, medicines, stock, today_fn=date.today):
        super().__init__(db, auth)
        self.medicines, self.stock, self.today_fn = medicines, stock, today_fn

    @requires("sales")
    def record_sale(self, med_id, quantity, allow_expired=False):
        med = self.medicines.get_medicine(med_id)
        if med is None:
            return Result(False, "Invalid medicine")
        qty = whole_number(quantity)
        if qty is None or qty <= 0:
            return Result(False, "Invalid quantity")
        if not self.stock.check_availability(med.id, qty):
            return Result(False, "Insufficient stock")
        if med.is_expired(self.today_fn()) and not allow_expired:
            return Result(False, "Medicine has expired", "expired")
        total = calculate_total(med.price, qty)
        failure = "Sale failed"
        try:
            self.db.begin_transaction()
            self.db.execute_update(
                "INSERT INTO SALE (Medicine_ID, Quantity, Total_Price, Sale_Date) "
                "VALUES (?, ?, ?, ?)", (med.id, qty, total, self.today_fn().isoformat()))
            failure = "Stock update failed"
            reduced = self.stock.reduce_stock(med.id, qty)
            if not reduced:
                self.db.rollback()
                return reduced
            self.db.commit()
        except DatabaseError:
            self.db.rollback()
            return Result(False, failure)
        return Result(True, f"Sale recorded. Total: {total:.2f}", total)
