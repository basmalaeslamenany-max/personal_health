"""Medication schedules, daily doses (with automatic 'Missed') and medical records.

Everything the GUI (gui_db.py) and the API (main.py) need lives here, so both use the
same rules. Functions raise ValueError with a short message when input is not valid.
"""
import os
import re
import shutil
import sqlite3
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from .db import friendly_error, session
from . import db_functions

GRACE_MINUTES = 120      # a dose becomes "Missed" this long after its time
EARLY_MINUTES = 60       # "Taken" is refused if it is earlier than this before the time
LOOKBACK_DAYS = 30       # how far back missed doses are filled in
MAX_ATTACHMENT_MB = 25
STATUSES = ("Taken", "Missed", "Skipped")
APP_DIR = Path(__file__).resolve().parent.parent
ATTACH_DIR = APP_DIR / "attachments"
ATTACH_PREFIX = "attachments/"


# ---------- validation helpers ----------
def parse_date(value, field):
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"{field} must be YYYY-MM-DD.")


def _optional_date(value, field):
    return None if value is None or str(value).strip() == "" else parse_date(value, field)


def clean_text(value, field, limit):
    value = (value or "").strip() if isinstance(value, str) or value is None else str(value).strip()
    if len(value) > limit:
        raise ValueError(f"{field} must be {limit} characters or fewer.")
    return value or None


def clean_times(times):
    result = []
    for item in times:
        item = str(item).strip()
        if not item:
            continue
        try:
            result.append(datetime.strptime(item, "%H:%M").strftime("%H:%M"))
        except ValueError:
            raise ValueError("Times must look like 08:00, 20:00")
    if not result:
        raise ValueError("Enter at least one time.")
    if len(set(result)) != len(result):
        raise ValueError("Times must be unique.")
    return result


def _medication_id(conn, name):
    row = conn.execute("SELECT Medication_ID FROM MEDICATIONS WHERE Name = ?", (name,)).fetchone()
    if row:
        return row[0]
    return conn.execute("INSERT INTO MEDICATIONS (Name) VALUES (?)", (name,)).lastrowid


def _schedule_fields(dosage, frequency, times, start, end):
    dosage = clean_text(dosage, "Dose", 100)
    frequency = clean_text(frequency, "Frequency", 100)
    times = clean_times(times)
    start = parse_date(start, "Start date")
    end = _optional_date(end, "End date")
    if end and end < start:
        raise ValueError("End date cannot be before start date.")
    return dosage, frequency, times, start.isoformat(), end.isoformat() if end else None


# ---------- schedules ----------
def create_schedule(user_id, name, dosage, frequency, times, start, end=None):
    name = clean_text(name, "Medication name", 255)
    if not name:
        raise ValueError("Medication name is required.")
    dosage, frequency, times, start, end = _schedule_fields(dosage, frequency, times, start, end)
    try:
        with session() as conn:
            med_id = _medication_id(conn, name)
            sid = conn.execute(
                "INSERT INTO MEDICATION_SCHEDULE (User_ID, Medication_ID, Dosage, Frequency, "
                "Start_Date, End_Date, Created_At) VALUES (?,?,?,?,?,?, datetime('now','localtime'))",
                (user_id, med_id, dosage, frequency, start, end)).lastrowid
            conn.executemany("INSERT INTO SCHEDULE_TIMES (Schedule_ID, Intake_Time) VALUES (?,?)",
                             [(sid, t) for t in times])
    except sqlite3.IntegrityError as error:
        raise ValueError(friendly_error(error)) from error
    return sid


def list_schedules(user_id):
    return db_functions.get_medication_schedule(user_id)


def get_schedule(user_id, schedule_id):
    for row in list_schedules(user_id):
        if row["Schedule_ID"] == schedule_id:
            return row
    raise ValueError("Schedule not found.")


def update_schedule(user_id, schedule_id, dosage, frequency, times, start, end=None):
    """Edit everything except the medication name (dose history is tied to the medication)."""
    get_schedule(user_id, schedule_id)               # ownership / existence check
    dosage, frequency, times, start, end = _schedule_fields(dosage, frequency, times, start, end)
    mark_overdue_as_missed(user_id)                  # settle the past before times change
    try:
        with session() as conn:
            conn.execute(
                "UPDATE MEDICATION_SCHEDULE SET Dosage=?, Frequency=?, Start_Date=?, End_Date=?, "
                "Created_At=datetime('now','localtime'), Stopped_At=NULL "
                "WHERE Schedule_ID=? AND User_ID=?",
                (dosage, frequency, start, end, schedule_id, user_id))
            conn.execute("DELETE FROM SCHEDULE_TIMES WHERE Schedule_ID=?", (schedule_id,))
            conn.executemany("INSERT INTO SCHEDULE_TIMES (Schedule_ID, Intake_Time) VALUES (?,?)",
                             [(schedule_id, t) for t in times])
    except sqlite3.IntegrityError as error:
        raise ValueError(friendly_error(error)) from error


def delete_schedule(user_id, schedule_id):
    with session() as conn:
        cur = conn.execute("DELETE FROM MEDICATION_SCHEDULE WHERE Schedule_ID=? AND User_ID=?",
                           (schedule_id, user_id))
        if cur.rowcount == 0:
            raise ValueError("Schedule not found.")


def stop_schedule(user_id, schedule_id):
    """Stops a schedule right now: it ends today, shows as 'Stopped', and today's doses whose
    time has not come yet disappear. History is kept. A schedule that has not started yet is
    removed instead. Returns 'stopped' or 'removed'."""
    today = date.today().isoformat()
    with session() as conn:
        row = conn.execute("SELECT Start_Date, End_Date, Stopped_At FROM MEDICATION_SCHEDULE "
                           "WHERE Schedule_ID=? AND User_ID=?", (schedule_id, user_id)).fetchone()
        if row is None or (row["End_Date"] and row["End_Date"] < today) or row["Stopped_At"]:
            raise ValueError("Active schedule not found.")
        if row["Start_Date"] > today:
            conn.execute("DELETE FROM MEDICATION_SCHEDULE WHERE Schedule_ID=?", (schedule_id,))
            return "removed"
        conn.execute("UPDATE MEDICATION_SCHEDULE SET End_Date=?, "
                     "Stopped_At=datetime('now','localtime') WHERE Schedule_ID=?",
                     (today, schedule_id))
        return "stopped"


def active_count(user_id):
    today = date.today().isoformat()
    with session() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM MEDICATION_SCHEDULE WHERE User_ID=? AND Start_Date<=? "
            "AND Stopped_At IS NULL AND (End_Date IS NULL OR End_Date>=?)", (user_id, today, today)).fetchone()[0]


# ---------- doses ----------
def mark_overdue_as_missed(user_id, now=None):
    """Doses whose time (+ grace period) has passed and that were never recorded become
    'Missed'. Existing records are never touched. Only the last LOOKBACK_DAYS are filled in,
    and nothing before the schedule was created."""
    now = now or datetime.now()
    today = now.date()
    new_rows = []
    with session() as conn:
        found = conn.execute(
            "SELECT s.Schedule_ID, s.Medication_ID, s.Start_Date, s.End_Date, s.Created_At, s.Stopped_At, "
            "t.Intake_Time FROM MEDICATION_SCHEDULE s "
            "JOIN SCHEDULE_TIMES t ON t.Schedule_ID = s.Schedule_ID "
            "WHERE s.User_ID=? AND s.Start_Date<=?", (user_id, today.isoformat())).fetchall()
        for r in found:
            start = date.fromisoformat(r["Start_Date"])
            last = min(date.fromisoformat(r["End_Date"]), today) if r["End_Date"] else today
            day = max(start, today - timedelta(days=LOOKBACK_DAYS))
            created = (datetime.strptime(r["Created_At"][:19], "%Y-%m-%d %H:%M:%S")
                       if r["Created_At"] else None)
            while day <= last:
                hour, minute = map(int, r["Intake_Time"].split(":"))
                scheduled = datetime(day.year, day.month, day.day, hour, minute)
                after_stop = bool(r["Stopped_At"]) and \
                    scheduled.strftime("%Y-%m-%d %H:%M") > r["Stopped_At"][:16]
                overdue = scheduled + timedelta(minutes=GRACE_MINUTES) <= now and not after_stop
                before_creation = (scheduled <= created) if created else (day == start)
                if overdue and not before_creation:
                    new_rows.append((user_id, r["Medication_ID"], r["Schedule_ID"],
                                     scheduled.strftime("%Y-%m-%d %H:%M")))
                day += timedelta(days=1)
        conn.executemany(
            "INSERT OR IGNORE INTO MEDICATION_HISTORY (User_ID, Medication_ID, Schedule_ID, "
            "Scheduled_Date_Time, Taken_Date_Time, Status) VALUES (?,?,?,?,NULL,'Missed')", new_rows)


def todays_doses(user_id):
    mark_overdue_as_missed(user_id)
    today = date.today().isoformat()
    with session() as conn:
        found = conn.execute("""
            SELECT s.Schedule_ID, m.Name, s.Dosage, s.Frequency, t.Intake_Time,
                   COALESCE(h.Status, 'Pending') AS Status
            FROM MEDICATION_SCHEDULE s
            JOIN MEDICATIONS m ON m.Medication_ID = s.Medication_ID
            JOIN SCHEDULE_TIMES t ON t.Schedule_ID = s.Schedule_ID
            LEFT JOIN MEDICATION_HISTORY h ON h.Schedule_ID = s.Schedule_ID
                 AND h.Scheduled_Date_Time = ? || ' ' || t.Intake_Time
            WHERE s.User_ID = ? AND s.Start_Date <= ? AND (s.End_Date IS NULL OR s.End_Date >= ?)
              AND (s.Stopped_At IS NULL OR h.Status IS NOT NULL
                   OR ? || ' ' || t.Intake_Time <= substr(s.Stopped_At, 1, 16))
            ORDER BY t.Intake_Time, m.Name""", (today, user_id, today, today, today)).fetchall()
    return [{"schedule_id": r["Schedule_ID"], "name": r["Name"], "dosage": r["Dosage"],
             "frequency": r["Frequency"], "time": r["Intake_Time"], "status": r["Status"]}
            for r in found]


def next_pending(doses):
    """The next pending dose; if everything left is already overdue, the earliest of those."""
    pending = [d for d in doses if d["status"] == "Pending"]
    now = datetime.now().strftime("%H:%M")
    upcoming = [d for d in pending if d["time"] >= now]
    return (upcoming or pending or [None])[0]


def record_dose(user_id, schedule_id, intake_time, status):
    if status not in STATUSES:
        raise ValueError("Status must be Taken, Missed or Skipped.")
    try:
        parsed = datetime.strptime(str(intake_time), "%H:%M")
    except ValueError:
        raise ValueError("Times must look like 08:00, 20:00")
    intake_time = parsed.strftime("%H:%M")
    now = datetime.now()
    scheduled = datetime.combine(now.date(), parsed.time())
    if status == "Missed" and scheduled > now:
        raise ValueError("You can't mark a future dose as missed.")
    if status == "Taken" and scheduled - now > timedelta(minutes=EARLY_MINUTES):
        raise ValueError("It is too early to mark this dose as taken.")
    today = now.date().isoformat()
    with session() as conn:
        cur = conn.execute("""
            INSERT INTO MEDICATION_HISTORY (User_ID, Medication_ID, Schedule_ID,
                Scheduled_Date_Time, Taken_Date_Time, Status)
            SELECT s.User_ID, s.Medication_ID, s.Schedule_ID, ?,
                   CASE WHEN ?='Taken' THEN datetime('now','localtime') ELSE NULL END, ?
            FROM MEDICATION_SCHEDULE s
            JOIN SCHEDULE_TIMES t ON t.Schedule_ID = s.Schedule_ID
            WHERE s.Schedule_ID=? AND s.User_ID=? AND t.Intake_Time=?
              AND s.Start_Date <= ? AND (s.End_Date IS NULL OR s.End_Date >= ?)
              AND (s.Stopped_At IS NULL OR ? || ' ' || t.Intake_Time <= substr(s.Stopped_At, 1, 16))
            ON CONFLICT(Schedule_ID, Scheduled_Date_Time) DO UPDATE SET
                Taken_Date_Time = excluded.Taken_Date_Time, Status = excluded.Status""",
            (f"{today} {intake_time}", status, status, schedule_id, user_id, intake_time,
             today, today, today))
        if cur.rowcount == 0:
            raise ValueError("Active medication dose not found.")


def adherence(user_id, days=7):
    """(taken, total) over the last `days` days. Missed doses are filled in first."""
    mark_overdue_as_missed(user_id)
    since = (date.today() - timedelta(days=days - 1)).isoformat()
    with session() as conn:
        rows = conn.execute("SELECT Status FROM MEDICATION_HISTORY "
                            "WHERE User_ID=? AND Scheduled_Date_Time>=?", (user_id, since)).fetchall()
    return sum(r["Status"] == "Taken" for r in rows), len(rows)


# ---------- medical records & attachments ----------
def _is_managed(value):
    return bool(value) and value.startswith(ATTACH_PREFIX) and "/" not in value[len(ATTACH_PREFIX):] \
        and "\\" not in value and ".." not in value


def resolve_attachment(value):
    """Absolute path of an attachment (copied ones live in ./attachments)."""
    return (APP_DIR / value) if _is_managed(value) else Path(value)


def store_attachment(source):
    """Copy a file into the app's attachments folder and return the stored relative path."""
    source = Path(str(source).strip())
    if not source.is_file():
        raise ValueError("Attachment file not found.")
    if source.stat().st_size > MAX_ATTACHMENT_MB * 1024 * 1024:
        raise ValueError(f"Attachment is larger than {MAX_ATTACHMENT_MB} MB.")
    ATTACH_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w.\-]", "_", source.name)[-80:]
    target = ATTACH_DIR / f"{uuid.uuid4().hex[:8]}_{safe}"
    shutil.copy2(source, target)
    return ATTACH_PREFIX + target.name


def prepare_attachment(value):
    """GUI helper: empty -> None, already stored -> unchanged, anything else -> copied in."""
    value = (value or "").strip()
    if not value:
        return None
    if _is_managed(value) and resolve_attachment(value).is_file():
        return value
    return store_attachment(value)


def _remove_if_unused(conn, value, skip_record_id=None):
    """Delete a copied attachment once no other record points to it."""
    if not _is_managed(value):
        return
    others = conn.execute("SELECT COUNT(*) FROM MEDICAL_RECORDS WHERE Attachments=? "
                          "AND Record_ID<>?", (value, skip_record_id or -1)).fetchone()[0]
    if others == 0:
        try:
            resolve_attachment(value).unlink()
        except OSError:
            pass


def delete_user_files(user_id):
    with session() as conn:
        for row in conn.execute("SELECT Record_ID, Attachments FROM MEDICAL_RECORDS "
                                "WHERE User_ID=?", (user_id,)).fetchall():
            _remove_if_unused(conn, row["Attachments"], row["Record_ID"])


def list_records(user_id):
    with session() as conn:
        return conn.execute("SELECT * FROM MEDICAL_RECORDS WHERE User_ID=? "
                            "ORDER BY Diagnosis_Date DESC, Record_ID DESC", (user_id,)).fetchall()


def _record_fields(condition, diagnosis_date, notes, attachment):
    condition = clean_text(condition, "Condition", 255)
    if not condition:
        raise ValueError("Condition is required.")
    when = _optional_date(diagnosis_date, "Diagnosis date")
    return (condition, when.isoformat() if when else None,
            clean_text(notes, "Doctor notes", 10000), clean_text(attachment, "Attachment", 1000))


def add_record(user_id, condition, diagnosis_date, notes, attachment):
    fields = _record_fields(condition, diagnosis_date, notes, attachment)
    try:
        with session() as conn:
            return conn.execute(
                "INSERT INTO MEDICAL_RECORDS (User_ID, Condition_Name, Diagnosis_Date, "
                "Doctor_Notes, Attachments) VALUES (?,?,?,?,?)", (user_id, *fields)).lastrowid
    except sqlite3.IntegrityError as error:
        raise ValueError(friendly_error(error)) from error


def update_record(user_id, record_id, condition, diagnosis_date, notes, attachment):
    fields = _record_fields(condition, diagnosis_date, notes, attachment)
    try:
        with session() as conn:
            old = conn.execute("SELECT Attachments FROM MEDICAL_RECORDS WHERE Record_ID=? "
                               "AND User_ID=?", (record_id, user_id)).fetchone()
            if old is None:
                raise ValueError("Record not found.")
            conn.execute("UPDATE MEDICAL_RECORDS SET Condition_Name=?, Diagnosis_Date=?, "
                         "Doctor_Notes=?, Attachments=? WHERE Record_ID=? AND User_ID=?",
                         (*fields, record_id, user_id))
            if old["Attachments"] != fields[3]:
                _remove_if_unused(conn, old["Attachments"])
    except sqlite3.IntegrityError as error:
        raise ValueError(friendly_error(error)) from error


def delete_record(user_id, record_id):
    with session() as conn:
        old = conn.execute("SELECT Attachments FROM MEDICAL_RECORDS WHERE Record_ID=? "
                           "AND User_ID=?", (record_id, user_id)).fetchone()
        if old is None:
            raise ValueError("Record not found.")
        conn.execute("DELETE FROM MEDICAL_RECORDS WHERE Record_ID=? AND User_ID=?",
                     (record_id, user_id))
        _remove_if_unused(conn, old["Attachments"])
