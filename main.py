import argparse
from pharmacy.db import DatabaseManager
from pharmacy.gui import App
from pharmacy.security import hash_password

DEMO = (("M001", "Paracetamol 500mg", 2.5, 100, "2028-06-30", 20),
        ("M002", "Amoxicillin 250mg", 8.0, 6, "2028-01-31", 10),
        ("M003", "Cough Syrup", 65.0, 25, "2026-01-31", 10))

def seed(db, demo):
    if not db.execute_query("SELECT 1 FROM USER"):
        for name, password, role in (("admin", "admin123", "Admin"),
                                     ("pharmacist", "pharma123", "Pharmacist")):
            db.execute_update("INSERT INTO USER (Username, Password, Role) VALUES (?, ?, ?)",
                              (name, hash_password(password), role))
    if demo and not db.execute_query("SELECT 1 FROM MEDICINE"):
        for row in DEMO:
            db.execute_update("INSERT INTO MEDICINE VALUES (?, ?, ?, ?, ?, ?)", row)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo-data", action="store_true")
    parser.add_argument("--db", default="pharmacy.db")
    args = parser.parse_args()
    database = DatabaseManager(args.db)
    seed(database, args.demo_data)
    App(database).mainloop()
