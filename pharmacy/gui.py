import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from .controllers import build
from .controllers.reports import format_report, export_csv
from .models import calculate_total, whole_number

def form(parent, labels):
    box = ttk.Frame(parent)
    box.pack(fill="x", pady=4)
    entries = []
    for i, text in enumerate(labels):
        ttk.Label(box, text=text).grid(row=0, column=i, sticky="w")
        entry = ttk.Entry(box, width=18)
        entry.grid(row=1, column=i, padx=2)
        entries.append(entry)
    return entries

def buttons(parent, *items, enabled=True):
    box = ttk.Frame(parent)
    box.pack(fill="x", pady=4)
    for text, command in items:
        ttk.Button(box, text=text, command=command,
                   state="normal" if enabled else "disabled").pack(side="left", padx=2)

def table(parent, columns):
    tree = ttk.Treeview(parent, columns=columns, show="headings", selectmode="browse")
    for c in columns:
        tree.heading(c, text=c)
        tree.column(c, width=100)
    tree.pack(fill="both", expand=True)
    tree.data = {}
    return tree

def fill(tree, rows):
    tree.delete(*tree.get_children())
    tree.data = {tree.insert("", "end", values=row): row for row in rows}

def selected(tree):
    picked = tree.selection()
    return tree.data[picked[0]] if picked else None

def copy_on_select(tree, entries):
    def copy(_):
        row = selected(tree)
        if row:
            for entry, value in zip(entries, row):
                entry.delete(0, "end")
                entry.insert(0, value)
    tree.bind("<<TreeviewSelect>>", copy)

class App(tk.Tk):
    def __init__(self, db):
        super().__init__()
        self.title("Pharmacy Inventory Management System")
        self.geometry("900x560")
        self.c = build(db)
        self.show_login()

    def clear(self):
        for widget in self.winfo_children():
            widget.destroy()

    def show_login(self):
        self.c.auth.logout()
        self.clear()
        box = ttk.Frame(self, padding=20)
        box.place(relx=0.5, rely=0.4, anchor="center")
        user, password = ttk.Entry(box), ttk.Entry(box, show="*")
        message = ttk.Label(box, foreground="red")

        def login(*_):
            result = self.c.auth.login(user.get(), password.get())
            if result:
                self.show_dashboard()
            else:
                message.config(text=result.message)

        for w in (ttk.Label(box, text="Username"), user, ttk.Label(box, text="Password"),
                  password, ttk.Button(box, text="Login", command=login), message):
            w.pack(pady=3)
        password.bind("<Return>", login)
        user.focus()

    def show_dashboard(self):
        self.clear()
        role = self.c.auth.current_user["Role"]
        top = ttk.Frame(self, padding=4)
        top.pack(fill="x")
        ttk.Label(top, text=f"Logged in as {role}").pack(side="left")
        ttk.Button(top, text="Logout", command=self.show_login).pack(side="right")
        self.status = ttk.Label(self, padding=4)
        self.status.pack(side="bottom", fill="x")
        book = ttk.Notebook(self)
        book.pack(fill="both", expand=True)
        self.refreshers = []
        for name, feature, make in (
                ("Medicines", "medicines", self.medicine_tab),
                ("Stock", "stock_view", self.stock_tab),
                ("Suppliers", "suppliers", self.supplier_tab),
                ("Sales", "sales", self.sales_tab),
                ("Reports", "reports", self.report_tab)):
            if self.c.auth.has_permission(role, feature):
                frame = ttk.Frame(book, padding=8)
                book.add(frame, text=name)
                make(frame)
        self.refresh()

    def refresh(self):
        for load in self.refreshers:
            load()

    def done(self, result):
        self.status.config(text=result.message, foreground="green" if result else "red")
        self.refresh()

    def medicine_tab(self, tab):
        e = form(tab, ("ID", "Name", "Price", "Quantity", "Expiry (YYYY-MM-DD)", "Min stock"))

        def add():
            self.done(self.c.medicine.add_medicine(*[x.get() for x in e]))

        def update():
            med_id, name, price, _, expiry, low = [x.get() for x in e]
            self.done(self.c.medicine.update_medicine(med_id, name, price, expiry, low))

        def delete():
            if messagebox.askyesno("Delete", f"Delete medicine {e[0].get()}?"):
                self.done(self.c.medicine.delete_medicine(e[0].get().strip()))

        buttons(tab, ("Add", add), ("Update", update), ("Delete", delete))
        ttk.Label(tab, text="Search by name or ID").pack(anchor="w")
        search = ttk.Entry(tab)
        search.pack(anchor="w")
        tree = table(tab, ("ID", "Name", "Price", "Quantity", "Expiry", "Min stock"))

        def load(*_):
            fill(tree, [m.row() for m in self.c.medicine.search_medicine(search.get()).data])

        search.bind("<KeyRelease>", load)
        copy_on_select(tree, e)
        self.refreshers.append(load)

    def stock_tab(self, tab):
        (amount,) = form(tab, ("Quantity",))
        low_only = tk.BooleanVar()

        def change(action):
            row = selected(tree)
            self.done(action(row[0] if row else "", amount.get()))

        buttons(tab, ("Add stock", lambda: change(self.c.stock.add_stock)),
                ("Set stock", lambda: change(self.c.stock.update_stock)),
                enabled=self.c.auth.has_permission(self.c.auth.current_user["Role"], "stock"))
        ttk.Checkbutton(tab, text="Low stock only", variable=low_only,
                        command=self.refresh).pack(anchor="w")
        tree = table(tab, ("ID", "Name", "Quantity", "Min stock", "Status"))

        def load():
            source = self.c.stock.get_low_stock_list if low_only.get() else self.c.stock.view_stock
            fill(tree, [(m.id, m.name, m.quantity, m.min_stock, m.status())
                        for m in source().data])

        self.refreshers.append(load)

    def supplier_tab(self, tab):
        e = form(tab, ("ID", "Name", "Contact"))

        def delete():
            if messagebox.askyesno("Delete", f"Delete supplier {e[0].get()}?"):
                self.done(self.c.supplier.delete_supplier(e[0].get().strip()))

        buttons(tab,
                ("Add", lambda: self.done(self.c.supplier.add_supplier(*[x.get() for x in e]))),
                ("Update", lambda: self.done(self.c.supplier.update_supplier(*[x.get() for x in e]))),
                ("Delete", delete))
        tree = table(tab, ("ID", "Name", "Contact"))
        copy_on_select(tree, e)
        self.refreshers.append(lambda: fill(
            tree, [(s.id, s.name, s.contact) for s in self.c.supplier.list_suppliers().data]))

    def sales_tab(self, tab):
        ttk.Label(tab, text="Medicine").pack(anchor="w")
        box = ttk.Combobox(tab, state="readonly", width=40)
        box.pack(anchor="w")
        (qty,) = form(tab, ("Quantity",))
        preview = ttk.Label(tab)
        preview.pack(anchor="w")
        meds = []

        def chosen():
            return meds[box.current()] if box.current() >= 0 else None

        def show_total(*_):
            med, n = chosen(), whole_number(qty.get())
            preview.config(text=f"Total: {calculate_total(med.price, n):.2f}"
                           if med and n and n > 0 else "")

        def sell():
            med_id = chosen().id if chosen() else ""
            result = self.c.sales.record_sale(med_id, qty.get())
            if result.data == "expired" and messagebox.askyesno(
                    "Expired medicine", "This medicine has expired. Sell anyway?"):
                result = self.c.sales.record_sale(med_id, qty.get(), allow_expired=True)
            self.done(result)

        box.bind("<<ComboboxSelected>>", show_total)
        qty.bind("<KeyRelease>", show_total)
        buttons(tab, ("Record Sale", sell))

        def load():
            meds[:] = self.c.medicine.search_medicine().data
            box["values"] = [f"{m.id} - {m.name}" for m in meds]

        self.refreshers.append(load)

    def report_tab(self, tab):
        text = tk.Text(tab, font="TkFixedFont", wrap="none")
        current = {}

        def show(kind):
            current.update(self.c.reports.generate(kind).data)
            text.delete("1.0", "end")
            text.insert("1.0", format_report(current))

        def export():
            if not current:
                return
            path = filedialog.asksaveasfilename(defaultextension=".csv",
                                                filetypes=[("CSV", "*.csv")])
            if path:
                export_csv(current, path)
                self.status.config(text=f"Saved {path}", foreground="green")

        buttons(tab, ("Stock", lambda: show("Stock")), ("Sales", lambda: show("Sales")),
                ("Low stock", lambda: show("Low stock")), ("Export CSV", export))
        text.pack(fill="both", expand=True)
