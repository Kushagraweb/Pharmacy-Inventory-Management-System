# Pharmacy Inventory Management System
Python 3 + Tkinter + SQLite, standard library only.

## Run on Linux
Install Tkinter first, using the line for your distro:

    sudo apt install python3-tk        # Ubuntu, Debian, Mint
    sudo dnf install python3-tkinter   # Fedora
    sudo pacman -S tk                  # Arch

Then, inside this folder:

    python3 main.py --demo-data

Logins: `admin` / `admin123`, `pharmacist` / `pharma123` (change before real use).

## Run the tests
Install pytest (on Fedora use `dnf`; on Arch the packages are `python-pytest python-pytest-cov`):

    sudo apt install python3-pytest python3-pytest-cov

Then, inside this folder:

    python3 -m pytest                                # all 180
    python3 -m pytest --cov=pharmacy                 # with coverage
    python3 -m pytest -k UT_SAL                      # one group, by ID
    python3 -m pytest -s tests/test_performance.py   # print timings

Test IDs match the Test Case Document and the Functional and Performance report.

## Not rebuilt yet
The MySQL backend (`--mysql`) and the Word report generator.
