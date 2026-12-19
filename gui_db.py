"""Adapter: gives app.py (Tkinter) simple `db.*` functions. Takes the GUI's text input,
converts it, and calls the shared back-end modules. Contains no SQL of its own."""
from . import auth, health_measurement, medications
from .db import initialize_database
from .db_functions import get_user_by_id


def init():
    initialize_database()


def _age(text):
    text = str(text).strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        raise ValueError("Age must be a whole number.")


def _times(text):
    return text.replace("،", ",").split(",")


# ---------- accounts ----------
def register(name, email, password, age="", gender=""):
    result = auth.register(name.strip(), email.strip(), password, _age(age), gender or None)
    if result != "Registration successful":
        raise ValueError(result)
    return login(email, password)


def login(email, password):
    result = auth.login(email.strip(), password)
    if not isinstance(result, dict):
        raise ValueError(result)
    return result["User_ID"]


def user(uid):
    return get_user_by_id(uid)


def update_user(uid, name, email, age, gender):
    result = auth.update_profile(uid, name.strip(), email.strip(), _age(age), gender or None)
    if result != "Profile updated successfully":
        raise ValueError(result)


def change_password(uid, current, new):
    result = auth.change_password(uid, current, new)
    if result != "Password changed successfully":
        raise ValueError(result)


def delete_account(uid, password):
    result = auth.delete_account(uid, password)
    if result != "Account deleted":
        raise ValueError(result)


# ---------- medications ----------
def schedules(uid):
    return medications.list_schedules(uid)


def add_schedule(uid, name, dose, freq, times, start, end):
    return medications.create_schedule(uid, name, dose, freq, _times(times), start, end)


def update_schedule(uid, schedule_id, dose, freq, times, start, end):
    medications.update_schedule(uid, schedule_id, dose, freq, _times(times), start, end)


def stop_schedule(uid, schedule_id):
    return medications.stop_schedule(uid, schedule_id)


def delete_schedule(uid, schedule_id):
    medications.delete_schedule(uid, schedule_id)


def todays_doses(uid):
    return medications.todays_doses(uid)


def record_dose(uid, dose, status):
    medications.record_dose(uid, dose["schedule_id"], dose["time"], status)


def dashboard(uid):
    doses = medications.todays_doses(uid)
    taken, total = medications.adherence(uid, 7)
    data = health_measurement.get_dashboard_data(uid)
    return {"doses": doses,
            "taken": sum(d["status"] == "Taken" for d in doses),
            "pending": [d for d in doses if d["status"] == "Pending"],
            "next_dose": medications.next_pending(doses),
            "active": medications.active_count(uid),
            "adherence": round(100 * taken / total) if total else None,
            "latest": data["latest"], "glucose_chart": data["glucose_chart"]}


# ---------- vitals ----------
def vitals(uid):
    return health_measurement.get_measurements(uid)


def add_vitals(uid, systolic, diastolic, sugar, heart, weight, when=""):
    return health_measurement.add_measurement(uid, systolic, diastolic, sugar, heart, weight, when)


def update_vitals(uid, measurement_id, systolic, diastolic, sugar, heart, weight, when=""):
    health_measurement.update_measurement(uid, measurement_id, systolic, diastolic, sugar,
                                          heart, weight, when)


def delete_vitals(uid, measurement_id):
    health_measurement.delete_measurement(uid, measurement_id)


# ---------- medical records ----------
def records(uid):
    return medications.list_records(uid)


def add_record(uid, condition, diag_date, notes, attachment):
    return medications.add_record(uid, condition, diag_date, notes,
                                  medications.prepare_attachment(attachment))


def update_record(uid, record_id, condition, diag_date, notes, attachment):
    medications.update_record(uid, record_id, condition, diag_date, notes,
                              medications.prepare_attachment(attachment))


def delete_record(uid, record_id):
    medications.delete_record(uid, record_id)


def attachment_path(value):
    path = medications.resolve_attachment(value)
    if not path.is_file():
        raise ValueError("Attachment file not found.")
    return path
