"""MediTrack back end: health measurements + dashboard data (HEALTH_MEASUREMENTS table)."""
import math
import sqlite3
from datetime import datetime

from .db import friendly_error, session


def to_number(text):
    # The GUI sends strings ("120"); convert to numbers. Empty text becomes None.
    if text is None or str(text).strip() == "":
        return None
    try:
        number = float(str(text).strip())
    except ValueError:
        raise ValueError("Please enter numbers only.")
    if not math.isfinite(number):
        raise ValueError("Please enter finite numbers.")
    return number


def parse_date_time(text):
    """Optional 'YYYY-MM-DD HH:MM' -> stored text, or None meaning 'now'."""
    if text is None or str(text).strip() == "":
        return None
    try:
        moment = datetime.strptime(str(text).strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        raise ValueError("Date and time must look like YYYY-MM-DD HH:MM.")
    if moment > datetime.now():
        raise ValueError("Date and time cannot be in the future.")
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def clean_values(systolic, diastolic, blood_sugar, heart_rate, weight):
    systolic = to_number(systolic)
    diastolic = to_number(diastolic)
    blood_sugar = to_number(blood_sugar)
    heart_rate = to_number(heart_rate)
    weight = to_number(weight)
    if (systolic is None) != (diastolic is None):
        raise ValueError("Enter both systolic and diastolic, or neither.")
    if systolic is None and blood_sugar is None and heart_rate is None and weight is None:
        raise ValueError("Enter at least one measurement.")
    if systolic is not None and systolic <= diastolic:
        raise ValueError("Systolic must be higher than diastolic.")
    if systolic is not None and not (30 <= systolic <= 300 and 20 <= diastolic <= 200):
        raise ValueError("Blood pressure is out of range.")
    if blood_sugar is not None and not (0 < blood_sugar <= 2000):
        raise ValueError("Glucose must be between 0 and 2000.")
    if heart_rate is not None and not (20 <= heart_rate <= 300):
        raise ValueError("Pulse must be between 20 and 300.")
    if weight is not None and not (0 < weight <= 700):
        raise ValueError("Weight must be between 0 and 700.")
    for number in (systolic, diastolic, heart_rate):
        if number is not None and number != int(number):
            raise ValueError("Pressure and pulse must be whole numbers.")
    to_int = lambda n: None if n is None else int(n)
    return to_int(systolic), to_int(diastolic), blood_sugar, to_int(heart_rate), weight


def _days(days):
    try:
        days = int(days)
    except (TypeError, ValueError):
        raise ValueError("Days must be a whole number.")
    if not 1 <= days <= 3650:
        raise ValueError("Days must be between 1 and 3650.")
    return "-" + str(days) + " days"


# ---------- 1) add ----------
def add_measurement(user_id, systolic=None, diastolic=None, blood_sugar=None,
                    heart_rate=None, weight=None, date_time=None):
    values = clean_values(systolic, diastolic, blood_sugar, heart_rate, weight)
    when = parse_date_time(date_time)
    try:
        with session() as conn:
            cur = conn.execute(
                "INSERT INTO HEALTH_MEASUREMENTS (User_ID, Systolic, Diastolic, Blood_Sugar, "
                "Heart_Rate, Weight, Date_Time) "
                "VALUES (?, ?, ?, ?, ?, ?, COALESCE(?, datetime('now', 'localtime')))",
                (user_id, *values, when))
            return cur.lastrowid
    except sqlite3.IntegrityError as error:
        raise ValueError(friendly_error(error)) from error


# ---------- 2) list ----------
def get_measurements(user_id):
    with session() as conn:
        return conn.execute(
            "SELECT * FROM HEALTH_MEASUREMENTS WHERE User_ID = ? "
            "ORDER BY Date_Time DESC, Measurement_ID DESC", (user_id,)).fetchall()


# ---------- 3) update (date_time=None keeps the stored time) ----------
def update_measurement(user_id, measurement_id, systolic, diastolic,
                       blood_sugar, heart_rate, weight, date_time=None):
    values = clean_values(systolic, diastolic, blood_sugar, heart_rate, weight)
    when = parse_date_time(date_time)
    try:
        with session() as conn:
            cur = conn.execute(
                "UPDATE HEALTH_MEASUREMENTS SET Systolic = ?, Diastolic = ?, Blood_Sugar = ?, "
                "Heart_Rate = ?, Weight = ?, Date_Time = COALESCE(?, Date_Time) "
                "WHERE Measurement_ID = ? AND User_ID = ?",
                (*values, when, measurement_id, user_id))
            changed = cur.rowcount
    except sqlite3.IntegrityError as error:
        raise ValueError(friendly_error(error)) from error
    if changed == 0:
        raise ValueError("Measurement not found.")
    return True


# ---------- 4) delete ----------
def delete_measurement(user_id, measurement_id):
    with session() as conn:
        cur = conn.execute(
            "DELETE FROM HEALTH_MEASUREMENTS WHERE Measurement_ID = ? AND User_ID = ?",
            (measurement_id, user_id))
        deleted = cur.rowcount
    if deleted == 0:
        raise ValueError("Measurement not found.")
    return True


# ---------- 5) latest value of each measurement ----------
def get_latest_measurements(user_id):
    latest = {}
    with session() as conn:
        for column in ("Blood_Sugar", "Heart_Rate", "Weight"):
            sql = ("SELECT " + column + ", Date_Time FROM HEALTH_MEASUREMENTS WHERE User_ID = ? "
                   "AND " + column + " IS NOT NULL ORDER BY Date_Time DESC, Measurement_ID DESC LIMIT 1")
            latest[column] = conn.execute(sql, (user_id,)).fetchone()
        latest["Blood_Pressure"] = conn.execute(
            "SELECT Systolic, Diastolic, Date_Time FROM HEALTH_MEASUREMENTS WHERE User_ID = ? "
            "AND Systolic IS NOT NULL ORDER BY Date_Time DESC, Measurement_ID DESC LIMIT 1",
            (user_id,)).fetchone()
    return latest


# ---------- 6) dashboard data ----------
def get_dashboard_data(user_id):
    with session() as conn:
        rows = conn.execute(
            "SELECT Date_Time, Blood_Sugar FROM HEALTH_MEASUREMENTS WHERE User_ID = ? "
            "AND Blood_Sugar IS NOT NULL ORDER BY Date_Time DESC, Measurement_ID DESC LIMIT 7",
            (user_id,)).fetchall()
    chart = [(row["Date_Time"][5:10], row["Blood_Sugar"]) for row in rows]
    chart.reverse()  # the chart starts from the oldest
    return {"latest": get_latest_measurements(user_id), "glucose_chart": chart}


# ---------- 7) history (last N days, oldest first) ----------
def get_measurement_history(user_id, days=30):
    period = _days(days)
    with session() as conn:
        return conn.execute(
            "SELECT * FROM HEALTH_MEASUREMENTS WHERE User_ID = ? "
            "AND Date_Time >= datetime('now', 'localtime', ?) "
            "ORDER BY Date_Time ASC, Measurement_ID ASC", (user_id, period)).fetchall()


# ---------- 8) summary (count / min / max / average per measurement) ----------
def get_health_summary(user_id, days=30):
    period = _days(days)
    summary = {}
    with session() as conn:
        for column in ("Systolic", "Diastolic", "Blood_Sugar", "Heart_Rate", "Weight"):
            sql = ("SELECT COUNT(" + column + ") AS readings, MIN(" + column + ") AS lowest, "
                   "MAX(" + column + ") AS highest, ROUND(AVG(" + column + "), 1) AS average "
                   "FROM HEALTH_MEASUREMENTS WHERE User_ID = ? "
                   "AND Date_Time >= datetime('now', 'localtime', ?)")
            summary[column] = dict(conn.execute(sql, (user_id, period)).fetchone())
    return summary
