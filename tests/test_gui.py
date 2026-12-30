"""Screen tests: drive the real Tkinter widgets (skipped when there is no display)."""
import tkinter as tk
from tkinter import ttk

import pytest

from conftest import add, login, stock_of
from pharmacy import gui


@pytest.fixture
def app(db):
    try:
        window = gui.App(db)
    except tk.TclError:
        pytest.skip("no display available")
    window.withdraw()
    yield window
    window.destroy()


@pytest.fixture
def stocked(app):
    add(login(app.c))
    app.c.auth.logout()
    return app


def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)


def every(parent, kind):
    return [w for w in walk(parent) if type(w) is kind]


def button(parent, text):
    return next(b for b in every(parent, ttk.Button) if str(b.cget("text")) == text)


def press(parent, text):
    button(parent, text).invoke()


def type_into(entries, *values):
    for entry, value in zip(entries, values):
        entry.delete(0, "end")
        entry.insert(0, value)


def sign_in(app, user="pharma", password=None):
    type_into(every(app, ttk.Entry), user, password or user + "123")
    press(app, "Login")


def tabs(app):
    book = every(app, ttk.Notebook)[0]
    return [book.tab(t, "text") for t in book.tabs()]


def open_tab(app, name):
    book = every(app, ttk.Notebook)[0]
    return app.nametowidget(book.tabs()[tabs(app).index(name)])


def test_FT_UI01_login_screen(app):
    _, password = every(app, ttk.Entry)
    assert str(password.cget("show")) == "*"
    sign_in(app, password="wrong")
    assert any(str(w.cget("foreground")) == "red" and str(w.cget("text"))
               for w in every(app, ttk.Label))
    assert not every(app, ttk.Notebook)
    sign_in(app)
    assert every(app, ttk.Notebook)


def test_FT_UI02_menus_follow_role(app):
    sign_in(app, "admin")
    assert "Suppliers" in tabs(app) and "Sales" not in tabs(app)
    press(app, "Logout")
    sign_in(app)
    assert "Sales" in tabs(app) and "Suppliers" not in tabs(app)


def test_FT_UI03_add_medicine_form(app):
    sign_in(app)
    tab = open_tab(app, "Medicines")
    entries = every(tab, ttk.Entry)
    type_into(entries, "M001", "Paracetamol", "2.5", "100", "2030-01-01", "10")
    press(tab, "Add")
    assert len(every(tab, ttk.Treeview)[0].get_children()) == 1
    type_into(entries, "M002", "Free", "0")
    press(tab, "Add")
    assert str(app.status.cget("foreground")) == "red"


def test_FT_UI04_stock_screen(stocked):
    sign_in(stocked)
    tab = open_tab(stocked, "Stock")
    tree = every(tab, ttk.Treeview)[0]
    tree.selection_set(tree.get_children()[0])
    type_into(every(tab, ttk.Entry), "40")
    press(tab, "Set stock")
    assert stock_of(stocked.c) == 40
    press(stocked, "Logout")
    sign_in(stocked, "admin")
    tab = open_tab(stocked, "Stock")
    assert all(button(tab, t).instate(["disabled"]) for t in ("Add stock", "Set stock"))


def test_FT_UI05_sales_screen(stocked):
    sign_in(stocked)
    tab = open_tab(stocked, "Sales")
    box = every(tab, ttk.Combobox)[0]
    quantity = every(tab, ttk.Entry)
    box.current(0)
    type_into(quantity, "10")
    box.event_generate("<<ComboboxSelected>>")
    assert any(str(w.cget("text")) == "Total: 25.00" for w in every(tab, ttk.Label))
    press(tab, "Record Sale")
    assert stock_of(stocked.c) == 90
    type_into(quantity, "999")
    press(tab, "Record Sale")
    assert str(stocked.status.cget("text")) == "Insufficient stock"


def test_FT_UI06_supplier_screen(app):
    sign_in(app, "admin")
    tab = open_tab(app, "Suppliers")
    type_into(every(tab, ttk.Entry), "S1", "Acme", "555")
    press(tab, "Add")
    assert len(every(tab, ttk.Treeview)[0].get_children()) == 1
    assert str(app.status.cget("foreground")) == "green"


def test_FT_UI07_reports_and_csv(stocked, tmp_path, monkeypatch):
    path = tmp_path / "report.csv"
    monkeypatch.setattr(gui.filedialog, "asksaveasfilename", lambda **_: str(path))
    sign_in(stocked)
    tab = open_tab(stocked, "Reports")
    text = every(tab, tk.Text)[0]
    for kind in ("Stock", "Sales", "Low stock"):
        press(tab, kind)
        assert kind.lower() + " report" in text.get("1.0", "end").lower()
    press(tab, "Export CSV")
    assert path.read_text().startswith("ID,Name")


def test_FT_UI08_logout(app):
    sign_in(app)
    press(app, "Logout")
    assert app.c.auth.current_user is None and len(every(app, ttk.Entry)) == 2
