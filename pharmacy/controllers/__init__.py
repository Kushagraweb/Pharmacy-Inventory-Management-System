from types import SimpleNamespace
from .auth import AuthController
from .medicine import MedicineController
from .stock import StockController
from .supplier import SupplierController
from .sales import SalesController
from .reports import ReportController

def build(db):
    auth = AuthController(db)
    medicine = MedicineController(db, auth)
    stock = StockController(db, auth, medicine)
    return SimpleNamespace(auth=auth, medicine=medicine, stock=stock,
                           supplier=SupplierController(db, auth),
                           sales=SalesController(db, auth, medicine, stock),
                           reports=ReportController(db, auth, medicine, stock))
