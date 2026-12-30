# Pharmacy Inventory Management System

A desktop application for a small pharmacy to manage medicines, stock, suppliers, sales and reports. It is built with Python 3, Tkinter and SQLite, and needs no third-party packages to run.

College project, KIET Group of Institutions.
**Team:** Kushagrah Mishra, Kushagrah Verma, Lakshya Pratap Singh, Lakshya Sharma

## Features

- Login with salted, hashed passwords (PBKDF2) and role-based access
- Add, update, delete and search medicines
- Add and set stock, with low-stock identification and no negative quantities
- Supplier management
- Sales that save the record and reduce stock in one transaction
- Stock, Sales and Low Stock reports, with CSV export

## Roles

| Feature   | Admin     | Pharmacist |
|-----------|-----------|------------|
| Medicines | Yes       | Yes        |
| Stock     | View only | Yes        |
| Suppliers | Yes       | No         |
| Sales     | No        | Yes        |
| Reports   | Yes       | Yes        |

## Getting started

Install Tkinter with the line for your Linux distribution:

```bash
sudo apt install python3-tk        # Ubuntu, Debian, Mint
sudo dnf install python3-tkinter   # Fedora
sudo pacman -S tk                  # Arch
```

Then run this from the project folder:

```bash
python3 main.py --demo-data
```

| Option        | Effect |
|---------------|--------|
| `--demo-data` | Adds three sample medicines if there are none yet |
| `--db PATH`   | Uses another database file (default: `pharmacy.db` in the current folder) |

### Default accounts

| Username     | Password    | Role       |
|--------------|-------------|------------|
| `admin`      | `admin123`  | Admin      |
| `pharmacist` | `pharma123` | Pharmacist |

These are for demonstration only. There is no screen for changing passwords yet, so do not use this build with real data.

## Business rules

- A medicine is **low on stock** when its quantity is below its minimum level (default 10).
- A medicine is **expired** when its expiry date is before today. Selling it asks for confirmation.
- A medicine that has sales records cannot be deleted.
- Updating a medicine does not change its quantity; use the Stock tab.

## Project structure

```
main.py                 entry point and default data
pharmacy/
  gui.py                Tkinter screens
  models.py             Medicine, Supplier, Result, validation
  security.py           password hashing
  db.py                 database access layer
  controllers/          auth, medicine, stock, supplier, sales, reports
tests/                  unit, integration, functional, GUI and performance tests
conftest.py             shared test fixtures
```

Requests go from a screen to a controller, which checks the user's role and the input, then reads or writes through `db.py`.

## Testing

```bash
sudo apt install python3-pytest python3-pytest-cov   # Fedora: use dnf
# Arch: sudo pacman -S python-pytest python-pytest-cov

python3 -m pytest                                # all tests
python3 -m pytest --cov=pharmacy                 # with coverage
python3 -m pytest -k UT_SAL                      # one group, by test ID
python3 -m pytest -s tests/test_performance.py   # show timings
```

| Group       | Tests |
|-------------|-------|
| Unit        | 107   |
| Integration | 18    |
| Functional (including 8 GUI) | 45 |
| Performance | 10    |
| **Total**   | **180** |

At the last run all 180 passed, with 97% line coverage of the `pharmacy` package (Python 3.12). GUI tests are skipped when no display is available.

## Backup

Close the application, then copy `pharmacy.db`.

## Known limitations

- No MySQL backend or Word report generator in this rebuild.
- No user management, password change or account lockout.
- No bill or receipt printing.
- Money is stored as floating point, rounded to two decimals.
- The class diagram's `User` and `Sale` classes are not implemented as separate classes.
- Not yet accepted by a real pharmacy user.
