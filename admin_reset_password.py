#!/usr/bin/env python3
"""Administrator utility: set a verified user's password after checking recovery offline."""
import getpass
import os
from pathlib import Path
from werkzeug.security import generate_password_hash

# Importing app initializes the configured SQLite/Neon database.
from app import connect_database

email = input("Verified account email: ").strip().lower()
password = getpass.getpass("New password (minimum 8 characters): ")
confirm = getpass.getpass("Confirm new password: ")
if len(password) < 8 or password != confirm:
    raise SystemExit("Passwords must match and contain at least 8 characters.")
db = connect_database()
try:
    user = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
    if not user:
        raise SystemExit("No account found for that email.")
    db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(password), user["id"]))
    db.execute("UPDATE password_recovery_requests SET status='completed' WHERE email=? AND status='pending'", (email,))
    db.commit()
    print("Password updated. Share the reset outcome only with the verified account owner through a trusted channel.")
finally:
    db.close()
