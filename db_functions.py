"""Plain user-table queries. Every function closes its connection, even on errors."""
from .db import session


def add_user(Username, Email, Password_Hash, Age=None, Gender=None):
    with session() as conn:
        conn.execute(
            "INSERT INTO USERS (Username, Email, Password_Hash, Age, Gender) VALUES (?,?,?,?,?)",
            (Username, Email, Password_Hash, Age, Gender))
    return True


def get_user(Email):
    with session() as conn:
        return conn.execute("SELECT * FROM USERS WHERE Email = ?", (Email,)).fetchone()


def get_user_by_id(User_ID):
    with session() as conn:
        return conn.execute("SELECT * FROM USERS WHERE User_ID = ?", (User_ID,)).fetchone()


def update_user(User_ID, Username, Email, Age=None, Gender=None):
    with session() as conn:
        cur = conn.execute(
            "UPDATE USERS SET Username = ?, Email = ?, Age = ?, Gender = ? WHERE User_ID = ?",
            (Username, Email, Age, Gender, User_ID))
        return cur.rowcount > 0


def update_password(User_ID, Password_Hash):
    with session() as conn:
        cur = conn.execute("UPDATE USERS SET Password_Hash = ? WHERE User_ID = ?",
                           (Password_Hash, User_ID))
        return cur.rowcount > 0


def delete_user(User_ID):
    with session() as conn:
        cur = conn.execute("DELETE FROM USERS WHERE User_ID = ?", (User_ID,))
        return cur.rowcount > 0


def get_medication_schedule(User_ID):
    with session() as conn:
        return conn.execute("""
            SELECT schedule.*, medication.Name
            FROM V_MEDICATION_SCHEDULE AS schedule
            JOIN MEDICATIONS AS medication ON medication.Medication_ID = schedule.Medication_ID
            WHERE schedule.User_ID = ?
            ORDER BY schedule.Start_Date, schedule.Schedule_ID""", (User_ID,)).fetchall()
