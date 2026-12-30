from ..models import Result
from ..security import verify_password

PERMISSIONS = {
    "Admin": {"medicines", "suppliers", "reports", "stock_view"},
    "Pharmacist": {"medicines", "stock", "stock_view", "sales", "reports"},
}

class AuthController:
    def __init__(self, db):
        self.db, self.current_user = db, None

    def login(self, username, password):
        username = (username or "").strip()
        if not username or not password:
            return Result(False, "Username and password are required")
        rows = self.db.execute_query(
            "SELECT Username, Password, Role FROM USER WHERE Username = ?", (username,))
        if not rows or not verify_password(password, rows[0]["Password"]):
            return Result(False, "Invalid username or password")
        self.current_user = rows[0]
        return Result(True, "Login successful", rows[0]["Role"])

    def logout(self):
        self.current_user = None

    def has_permission(self, role, feature):
        return feature in PERMISSIONS.get(role, ())

    def check_access(self, feature):
        if self.current_user is None:
            return Result(False, "Please log in first")
        if not self.has_permission(self.current_user["Role"], feature):
            return Result(False, "Access denied")
        return None
