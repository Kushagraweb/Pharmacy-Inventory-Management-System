import csv
from ..models import Result
from .base import Controller, requires

def _report(title, headers, rows, summary):
    return Result(True, data={"title": title, "headers": headers, "rows": rows, "summary": summary})

class ReportController(Controller):
    def __init__(self, db, auth, medicines, stock):
        super().__init__(db, auth)
        self.medicines, self.stock = medicines, stock

    @requires("reports")
    def stock_report(self):
        rows = [(m.id, m.name, m.quantity, m.expiry, m.status()) for m in self.medicines.all()]
        return _report("Stock Report", ("ID", "Name", "Qty", "Expiry", "Status"), rows,
                       f"{len(rows)} medicines")

    @requires("reports")
    def sales_report(self):
        data = self.db.execute_query(
            "SELECT s.Sale_Date, m.Name, s.Quantity, s.Total_Price FROM SALE s "
            "JOIN MEDICINE m ON m.Medicine_ID = s.Medicine_ID ORDER BY s.Sale_ID")
        rows = [tuple(r.values()) for r in data]
        return _report("Sales Report", ("Date", "Medicine", "Qty", "Total"), rows,
                       f"Total revenue: {sum(r[3] for r in rows):.2f}")

    @requires("reports")
    def low_stock_report(self):
        rows = [(m.id, m.name, m.quantity, m.min_stock)
                for m in self.stock.get_low_stock_list().data]
        return _report("Low Stock Report", ("ID", "Name", "Qty", "Min"), rows,
                       f"{len(rows)} low-stock medicines")

    def generate(self, kind):
        report = {"Stock": self.stock_report, "Sales": self.sales_report,
                  "Low stock": self.low_stock_report}.get(kind)
        return report() if report else Result(False, "Unknown report type")

def format_report(r):
    table = [r["headers"]] + [tuple(map(str, row)) for row in r["rows"]]
    widths = [max(len(row[i]) for row in table) for i in range(len(r["headers"]))]
    lines = ["  ".join(c.ljust(w) for c, w in zip(row, widths)) for row in table]
    lines.insert(1, "-" * len(lines[0]))
    if not r["rows"]:
        lines.append("(no records)")
    return "\n".join([r["title"], ""] + lines + ["", r["summary"]])

def export_csv(r, path):
    def safe(v):  # stop spreadsheets running text as a formula
        return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(r["headers"])
        writer.writerows([safe(v) for v in row] for row in r["rows"])
