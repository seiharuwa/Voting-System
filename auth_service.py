from config.db import get_connection

# ── Predefined admin account ───────────────────────────────────────────────────
# This admin can log in directly without being in the database.
PREDEFINED_ADMIN = {
    "email": "admin@votingsystem.com",
    "password": "admin123",
    "name": "Administrator",
    "role": "admin",
}


def login_user(email, password):
    """
    Returns a tuple (id, name, email, role) on success, or None on failure.
    Login is only allowed for:
      - The predefined admin account, OR
      - Users who have already registered in the database.
    """
    # ── Check predefined admin first ──────────────────────────
    if (email == PREDEFINED_ADMIN["email"] and
            password == PREDEFINED_ADMIN["password"]):
        return (0, PREDEFINED_ADMIN["name"], email, "admin")

    # ── Check registered users in the database ────────────────
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT user_id, full_name, email, 'user' AS role
            FROM users
            WHERE email=%s AND password_hash=%s
        """, (email, password))

        user = cursor.fetchone()
        conn.close()

        return user  # None if not found

    except Exception as ex:
        print(f"[DB ERROR] login_user: {ex}")
        return None


def register_user(name, email, address, password):
    """Insert a new user into the database. Raises on duplicate email."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO users (full_name, email, address, password_hash, role)
        VALUES (%s, %s, %s, %s, %s)
    """, (name, email, address, password, "user"))

    conn.commit()
    conn.close()


def email_is_registered(email):
    """
    Return True if the email belongs to the predefined admin or an existing
    user row in the database.  Used by the Forgot Password flow.
    """
    # Admin email is always valid
    if email == PREDEFINED_ADMIN["email"]:
        return True

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM users WHERE email=%s LIMIT 1", (email,)
        )
        found = cursor.fetchone() is not None
        conn.close()
        return found
    except Exception as ex:
        print(f"[DB ERROR] email_is_registered: {ex}")
        return False

def update_password(email, new_password):
    """Update the password for an existing user in the database."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET password_hash=%s WHERE email=%s",
            (new_password, email)
        )
        conn.commit()
        conn.close()
    except Exception as ex:
        print(f"[DB ERROR] update_password: {ex}")
