from ..db import IntegrityViolation
from ..models import Result, Supplier
from .base import Controller, requires

class SupplierController(Controller):
    @requires("suppliers")
    def add_supplier(self, id, name, contact):
        s, error = Supplier.from_input(id, name, contact)
        if error:
            return Result(False, error)
        try:
            self.db.execute_update("INSERT INTO SUPPLIER VALUES (?, ?, ?)",
                                   (s.id, s.name, s.contact))
        except IntegrityViolation:
            return Result(False, "A record with this ID already exists")
        return Result(True, "Supplier added", s)

    @requires("suppliers")
    def update_supplier(self, id, name, contact):
        s, error = Supplier.from_input(id, name, contact)
        if error:
            return Result(False, error)
        count = self.db.execute_update(
            "UPDATE SUPPLIER SET Name = ?, Contact = ? WHERE Supplier_ID = ?",
            (s.name, s.contact, s.id))
        return Result(True, "Supplier updated", s) if count else Result(False, "Record not found")

    @requires("suppliers")
    def delete_supplier(self, id):
        count = self.db.execute_update("DELETE FROM SUPPLIER WHERE Supplier_ID = ?", (id,))
        return Result(True, "Supplier deleted") if count else Result(False, "Record not found")

    @requires("suppliers")
    def view_supplier(self, id):
        rows = self.db.execute_query("SELECT * FROM SUPPLIER WHERE Supplier_ID = ?", (id,))
        if not rows:
            return Result(False, "Record not found")
        return Result(True, data=Supplier(*rows[0].values()))

    @requires("suppliers")
    def list_suppliers(self):
        rows = self.db.execute_query("SELECT * FROM SUPPLIER ORDER BY Name")
        return Result(True, data=[Supplier(*r.values()) for r in rows])
