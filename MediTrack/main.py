import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Literal

import jwt
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field

from back_end import auth, health_measurement, medications
from back_end import db as database
from back_end.auth import login, register, update_profile
from back_end.db_functions import get_user_by_id


@asynccontextmanager
async def lifespan(_: FastAPI):
    database.initialize_database()
    yield


app = FastAPI(title="Health Tracker API", lifespan=lifespan)
bearer_scheme = HTTPBearer(auto_error=False)


# ---------- request models ----------
class RegisterRequest(BaseModel):
    Username: str = Field(min_length=1, max_length=255)
    Email: EmailStr
    Password: str = Field(min_length=8, max_length=1024)
    Age: int | None = Field(default=None, ge=1, le=129)
    Gender: Literal["Male", "Female", "Other"] | None = None


class LoginRequest(BaseModel):
    Email: EmailStr
    Password: str


class ProfileUpdate(BaseModel):
    Username: str | None = Field(default=None, min_length=1, max_length=255)
    Email: EmailStr | None = None
    Age: int | None = Field(default=None, ge=1, le=129)
    Gender: Literal["Male", "Female", "Other"] | None = None


class PasswordChange(BaseModel):
    Current_Password: str
    New_Password: str = Field(min_length=8, max_length=1024)


class AccountDelete(BaseModel):
    Password: str


class MedicationScheduleCreate(BaseModel):
    Name: str = Field(min_length=1, max_length=255)
    Dosage: str | None = Field(default=None, max_length=100)
    Frequency: str | None = Field(default=None, max_length=100)
    Intake_Times: list[str] = Field(min_length=1)
    Start_Date: date
    End_Date: date | None = None


class MedicationScheduleUpdate(BaseModel):
    """Replaces dose, frequency, times and dates (the medication name cannot change)."""
    Dosage: str | None = Field(default=None, max_length=100)
    Frequency: str | None = Field(default=None, max_length=100)
    Intake_Times: list[str] = Field(min_length=1)
    Start_Date: date
    End_Date: date | None = None


class DoseUpdate(BaseModel):
    Intake_Time: str
    Status: Literal["Taken", "Missed", "Skipped"]


class VitalCreate(BaseModel):
    Systolic: float | None = None
    Diastolic: float | None = None
    Blood_Sugar: float | None = None
    Heart_Rate: float | None = None
    Weight: float | None = None
    Date_Time: datetime | None = None   # optional: log an older reading


class VitalUpdate(VitalCreate):
    pass


class MedicalRecordCreate(BaseModel):
    Condition_Name: str = Field(min_length=1, max_length=255)
    Diagnosis_Date: date | None = None
    Doctor_Notes: str | None = None
    Attachments: str | None = None


# ---------- helpers ----------
def _jwt_secret() -> str:
    secret = os.environ.get("JWT_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise HTTPException(status_code=503,
                            detail="JWT_SECRET_KEY must be configured with at least 32 bytes.")
    return secret


def _create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=30)},
                      _jwt_secret(), algorithm="HS256")


def _unauthorized(detail, bearer=True):
    return HTTPException(status_code=401, detail=detail,
                         headers={"WWW-Authenticate": "Bearer"} if bearer else None)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Bearer token required.")
    try:
        claims = jwt.decode(credentials.credentials, _jwt_secret(), algorithms=["HS256"],
                            options={"require": ["exp", "sub"]})
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError):
        raise _unauthorized("Invalid or expired token.")
    user = get_user_by_id(user_id)
    if user is None:
        raise _unauthorized("Invalid or expired token.")
    return {key: user[key] for key in ("User_ID", "Username", "Email", "Age", "Gender")}


def _as_dicts(rows):
    return [dict(row) for row in rows]


def _bad_request(error: ValueError) -> HTTPException:
    """Back-end ValueErrors become 404 when something was not found, otherwise 422."""
    message = str(error)
    return HTTPException(status_code=404 if "not found" in message.lower() else 422,
                         detail=message)


def _hhmm(value: datetime | None):
    return value.strftime("%Y-%m-%d %H:%M") if value else None


# ---------- accounts ----------
@app.get("/")
def root():
    return {"status": "running"}


@app.post("/register", status_code=201)
def register_user(data: RegisterRequest):
    result = register(data.Username, str(data.Email), data.Password, data.Age, data.Gender)
    if result == "Email already exists":
        raise HTTPException(status_code=409, detail=result)
    if result != "Registration successful":
        raise HTTPException(status_code=400, detail=result)
    return {"message": result}


@app.post("/login")
def login_user(data: LoginRequest):
    result = login(str(data.Email), data.Password)
    if not isinstance(result, dict):
        if result == auth.TOO_MANY:
            raise HTTPException(status_code=429, detail=result)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return {**result, "access_token": _create_access_token(result["User_ID"]),
            "token_type": "bearer"}


@app.get("/profile")
def read_profile(current_user=Depends(get_current_user)):
    return current_user


@app.patch("/profile")
def modify_profile(data: ProfileUpdate, current_user=Depends(get_current_user)):
    updates = data.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Provide at least one field.")
    if "Username" in updates and updates["Username"] is None:
        raise HTTPException(status_code=422, detail="Username cannot be null.")
    if "Email" in updates and updates["Email"] is None:
        raise HTTPException(status_code=422, detail="Email cannot be null.")
    result = update_profile(current_user["User_ID"],
                            updates.get("Username", current_user["Username"]),
                            str(updates.get("Email", current_user["Email"])),
                            updates.get("Age", current_user["Age"]),
                            updates.get("Gender", current_user["Gender"]))
    if result == "Email already exists":
        raise HTTPException(status_code=409, detail=result)
    if result == "User not found":
        raise HTTPException(status_code=404, detail=result)
    if result != "Profile updated successfully":
        raise HTTPException(status_code=400, detail=result)
    return get_current_user_by_id(current_user["User_ID"])


def get_current_user_by_id(user_id):
    user = get_user_by_id(user_id)
    return {key: user[key] for key in ("User_ID", "Username", "Email", "Age", "Gender")}


@app.post("/profile/password")
def change_password(data: PasswordChange, current_user=Depends(get_current_user)):
    result = auth.change_password(current_user["User_ID"], data.Current_Password, data.New_Password)
    if result != "Password changed successfully":
        raise HTTPException(status_code=400, detail=result)
    return {"message": result}


@app.delete("/profile", status_code=204)
def delete_profile(data: AccountDelete, current_user=Depends(get_current_user)):
    result = auth.delete_account(current_user["User_ID"], data.Password)
    if result != "Account deleted":
        raise HTTPException(status_code=400, detail=result)
    return Response(status_code=204)


# ---------- medication schedules ----------
@app.get("/medication-schedules")
def list_medication_schedules(current_user=Depends(get_current_user)):
    return _as_dicts(medications.list_schedules(current_user["User_ID"]))


@app.post("/medication-schedules", status_code=201)
def create_medication_schedule(data: MedicationScheduleCreate,
                               current_user=Depends(get_current_user)):
    try:
        schedule_id = medications.create_schedule(
            current_user["User_ID"], data.Name, data.Dosage, data.Frequency,
            data.Intake_Times, data.Start_Date, data.End_Date)
    except ValueError as error:
        raise _bad_request(error)
    return {"Schedule_ID": schedule_id}


@app.put("/medication-schedules/{schedule_id}")
def update_medication_schedule(schedule_id: int, data: MedicationScheduleUpdate,
                               current_user=Depends(get_current_user)):
    try:
        medications.update_schedule(current_user["User_ID"], schedule_id, data.Dosage,
                                    data.Frequency, data.Intake_Times, data.Start_Date,
                                    data.End_Date)
    except ValueError as error:
        raise _bad_request(error)
    return {"message": "Medication schedule updated."}


@app.delete("/medication-schedules/{schedule_id}", status_code=204)
def delete_medication_schedule(schedule_id: int, current_user=Depends(get_current_user)):
    try:
        medications.delete_schedule(current_user["User_ID"], schedule_id)
    except ValueError as error:
        raise _bad_request(error)
    return Response(status_code=204)


@app.post("/medication-schedules/{schedule_id}/stop")
def stop_medication_schedule(schedule_id: int, current_user=Depends(get_current_user)):
    try:
        outcome = medications.stop_schedule(current_user["User_ID"], schedule_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
    return {"message": "Medication schedule stopped." if outcome == "stopped"
            else "The medication had not started yet, so the schedule was removed."}


@app.get("/medication-doses/today")
def list_todays_doses(current_user=Depends(get_current_user)):
    return [{"Schedule_ID": d["schedule_id"], "Name": d["name"], "Dosage": d["dosage"],
             "Frequency": d["frequency"], "Intake_Time": d["time"], "Status": d["status"]}
            for d in medications.todays_doses(current_user["User_ID"])]


@app.post("/medication-schedules/{schedule_id}/doses")
def record_medication_dose(schedule_id: int, data: DoseUpdate,
                           current_user=Depends(get_current_user)):
    try:
        medications.record_dose(current_user["User_ID"], schedule_id, data.Intake_Time, data.Status)
    except ValueError as error:
        raise _bad_request(error)
    return {"message": "Dose status recorded."}


# ---------- vitals ----------
@app.get("/vitals")
def list_vitals(current_user=Depends(get_current_user)):
    return _as_dicts(health_measurement.get_measurements(current_user["User_ID"]))


@app.get("/vitals/history")
def vitals_history(days: int = 30, current_user=Depends(get_current_user)):
    try:
        return _as_dicts(health_measurement.get_measurement_history(current_user["User_ID"], days))
    except ValueError as error:
        raise _bad_request(error)


@app.get("/vitals/summary")
def vitals_summary(days: int = 30, current_user=Depends(get_current_user)):
    try:
        return health_measurement.get_health_summary(current_user["User_ID"], days)
    except ValueError as error:
        raise _bad_request(error)


@app.get("/dashboard")
def dashboard(current_user=Depends(get_current_user)):
    uid = current_user["User_ID"]
    doses = medications.todays_doses(uid)
    taken, total = medications.adherence(uid, 7)
    data = health_measurement.get_dashboard_data(uid)
    return {"doses_today": len(doses),
            "doses_taken": sum(d["status"] == "Taken" for d in doses),
            "active_medications": medications.active_count(uid),
            "adherence_7_days": round(100 * taken / total) if total else None,
            "latest": {key: (dict(row) if row else None) for key, row in data["latest"].items()},
            "glucose_chart": data["glucose_chart"]}


@app.post("/vitals", status_code=201)
def create_vital(data: VitalCreate, current_user=Depends(get_current_user)):
    try:
        measurement_id = health_measurement.add_measurement(
            current_user["User_ID"], data.Systolic, data.Diastolic, data.Blood_Sugar,
            data.Heart_Rate, data.Weight, _hhmm(data.Date_Time))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    return {"Measurement_ID": measurement_id}


@app.patch("/vitals/{measurement_id}")
def modify_vital(measurement_id: int, data: VitalUpdate, current_user=Depends(get_current_user)):
    with database.session() as connection:
        existing = connection.execute(
            "SELECT * FROM HEALTH_MEASUREMENTS WHERE Measurement_ID = ? AND User_ID = ?",
            (measurement_id, current_user["User_ID"])).fetchone()
    if existing is None:
        raise HTTPException(status_code=404, detail="Measurement not found.")
    updates = data.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Provide at least one measurement.")
    when = _hhmm(updates.pop("Date_Time", None))
    values = dict(existing)
    values.update(updates)
    try:
        health_measurement.update_measurement(
            current_user["User_ID"], measurement_id, values["Systolic"], values["Diastolic"],
            values["Blood_Sugar"], values["Heart_Rate"], values["Weight"], when)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    return {"message": "Measurement updated."}


@app.delete("/vitals/{measurement_id}", status_code=204)
def remove_vital(measurement_id: int, current_user=Depends(get_current_user)):
    try:
        health_measurement.delete_measurement(current_user["User_ID"], measurement_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
    return Response(status_code=204)


# ---------- medical records ----------
@app.get("/medical-records")
def list_medical_records(current_user=Depends(get_current_user)):
    return _as_dicts(medications.list_records(current_user["User_ID"]))


@app.post("/medical-records", status_code=201)
def create_medical_record(data: MedicalRecordCreate, current_user=Depends(get_current_user)):
    try:
        record_id = medications.add_record(current_user["User_ID"], data.Condition_Name,
                                           data.Diagnosis_Date, data.Doctor_Notes, data.Attachments)
    except ValueError as error:
        raise _bad_request(error)
    return {"Record_ID": record_id}


@app.put("/medical-records/{record_id}")
def update_medical_record(record_id: int, data: MedicalRecordCreate,
                          current_user=Depends(get_current_user)):
    try:
        medications.update_record(current_user["User_ID"], record_id, data.Condition_Name,
                                  data.Diagnosis_Date, data.Doctor_Notes, data.Attachments)
    except ValueError as error:
        raise _bad_request(error)
    return {"message": "Medical record updated."}


@app.delete("/medical-records/{record_id}", status_code=204)
def remove_medical_record(record_id: int, current_user=Depends(get_current_user)):
    try:
        medications.delete_record(current_user["User_ID"], record_id)
    except ValueError as error:
        raise _bad_request(error)
    return Response(status_code=204)
