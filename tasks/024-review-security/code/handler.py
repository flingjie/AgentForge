"""A handler with multiple security vulnerabilities."""

import hashlib
import os
import sqlite3


# ISSUE: hardcoded credentials in source code
DB_PASSWORD = "super_secret_123"
API_KEY = "sk-abc123def456"

# ISSUE: using weak hashing algorithm
def hash_password(password: str) -> str:
    return hashlib.md5(password.encode()).hexdigest()


def authenticate(username: str, password: str) -> bool:
    # ISSUE: SQL injection via string interpolation
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"
    cursor.execute(query)
    result = cursor.fetchone()
    conn.close()
    return result is not None


def get_user_profile(user_id: int, requester_id: int) -> dict:
    # ISSUE: no authorization check — any user can access any profile
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, email, password_hash FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {
            "id": row[0],
            "username": row[1],
            "email": row[2],
            # ISSUE: exposing password_hash to API response
            "password_hash": row[3],
        }
    return {}


def execute_command(user_input: str) -> str:
    # ISSUE: no input sanitization — command injection
    return os.popen(f"echo {user_input}").read()


def validate_email(email: str) -> bool:
    # ISSUE: naive email validation
    # allows emails like "admin@localhost" which may be valid format
    # but also would pass "<script>alert('xss')</script>@x.com"
    return "@" in email and "." in email.split("@")[1]


def process_data(data: str) -> str:
    # ISSUE: eval of untrusted input
    result = eval(data)
    return str(result)
