from ..db import IntegrityViolation
from ..models import Medicine, Result
from .base import Controller, requires

class MedicineController(Controller):
    def get_medicine(self, med_id):
        rows = self.db.execute_query("SELECT * FROM MEDICINE WHERE Medicine_ID = ?",
                                     (str(med_id or "").strip(),))
        return Medicine(*rows[0].values()) if rows else None

    def all(self):
        rows = self.db.execute_query("SELECT * FROM MEDICINE ORDER BY Name")
        return [Medicine(*r.values()) for r in rows]

    @requires("medicines")
    def add_medicine(self, *fields):
        m, error = Medicine.from_input(*fields)
        if error:
            return Result(False, error)
        try:
            self.db.execute_update("INSERT INTO MEDICINE VALUES (?, ?, ?, ?, ?, ?)", m.row())
        except IntegrityViolation:
            return Result(False, "A record with this ID already exists")
        return Result(True, "Medicine added", m)

    @requires("medicines")
    def update_medicine(self, med_id, name, price, expiry, min_stock=""):
        old = self.get_medicine(med_id)
        if old is None:
            return Result(False, "Record not found")
        m, error = Medicine.from_input(old.id, name, price, old.quantity, expiry,
                                       min_stock if min_stock != "" else old.min_stock)
        if error:
            return Result(False, error)
        self.db.execute_update(
            "UPDATE MEDICINE SET Name = ?, Price = ?, Expiry_Date = ?, Min_Stock_Level = ? "
            "WHERE Medicine_ID = ?", (m.name, m.price, m.expiry, m.min_stock, m.id))
        return Result(True, "Medicine updated", m)

    @requires("medicines")
    def delete_medicine(self, med_id):
        try:
            count = self.db.execute_update("DELETE FROM MEDICINE WHERE Medicine_ID = ?", (med_id,))
        except IntegrityViolation:
            return Result(False, "Cannot delete a medicine that has sales records")
        return Result(True, "Medicine deleted") if count else Result(False, "Record not found")

    @requires("medicines")
    def search_medicine(self, keyword=""):
        k = keyword.strip().lower()
        return Result(True, data=[m for m in self.all()
                                  if k in m.id.lower() or k in m.name.lower()])
