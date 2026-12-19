"""Accounts: registration, login (with lock-out), password hashing and changes."""
import hashlib
import hmac
import re
import secrets
import sqlite3
import time

from . import medications
from .db_functions import (add_user, delete_user, get_user, get_user_by_id,
                           update_password, update_user)

ITERATIONS = 600_000          # current PBKDF2 cost
LEGACY_ITERATIONS = 300_000   # hashes created by older versions ("salt$hash")
MAX_ATTEMPTS = 5
LOCK_SECONDS = 300
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

BAD_LOGIN = "Incorrect email or password"
TOO_MANY = "Too many failed attempts. Try again in a few minutes."

_failures = {}   # email -> list of failure timestamps (kept in memory only)
_dummy = None


# ---------- passwords ----------
def _pbkdf2(password, salt, iterations):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations).hex()


def hash_password(password):
    salt = secrets.token_hex(16)
    return f"pbkdf2_sha256${ITERATIONS}${salt}${_pbkdf2(password, salt, ITERATIONS)}"


def _parse(stored):
    parts = (stored or "").split("$")
    try:
        if len(parts) == 2:
            return LEGACY_ITERATIONS, parts[0], parts[1]
        if len(parts) == 4 and parts[0] == "pbkdf2_sha256":
            return int(parts[1]), parts[2], parts[3]
    except ValueError:
        pass
    return None


def verify_password(password, stored):
    parsed = _parse(stored)
    if parsed is None:
        return False
    iterations, salt, original = parsed
    return hmac.compare_digest(_pbkdf2(password, salt, iterations), original)


def needs_rehash(stored):
    parsed = _parse(stored)
    return parsed is None or parsed[0] < ITERATIONS


def _dummy_hash():
    """Used when the email does not exist, so both cases take the same time."""
    global _dummy
    if _dummy is None:
        _dummy = hash_password("not-a-real-password")
    return _dummy


# ---------- lock-out after repeated failures ----------
def _key(email):
    return (email or "").strip().lower()


def _is_locked(email):
    now = time.time()
    recent = [t for t in _failures.get(_key(email), []) if now - t < LOCK_SECONDS]
    _failures[_key(email)] = recent
    return len(recent) >= MAX_ATTEMPTS


def _record_failure(email):
    _failures.setdefault(_key(email), []).append(time.time())


# ---------- validation ----------
def _validate_profile_fields(Age, Gender):
    if Age is not None and (not isinstance(Age, int) or isinstance(Age, bool) or not 1 <= Age < 130):
        return "Age must be between 1 and 129"
    if Gender is not None and Gender not in ("Male", "Female", "Other"):
        return "Gender must be Male, Female, or Other"
    return None


def _validate_identity(Username, Email):
    if not Username or not Email:
        return "Please fill all required fields"
    if len(Username) > 255 or len(Email) > 255:
        return "Name or email is too long."
    if not EMAIL_RE.match(Email):
        return "Please enter a valid email address"
    return None


# ---------- public API ----------
def register(Username, Email, Password, Age=None, Gender=None):
    Username, Email = (Username or "").strip(), (Email or "").strip()
    if not Password:
        return "Please fill all required fields"
    error = _validate_identity(Username, Email)
    if error:
        return error
    if len(Password) < 8:
        return "Password must be at least 8 characters"
    error = _validate_profile_fields(Age, Gender)
    if error:
        return error
    if get_user(Email):
        return "Email already exists"
    try:
        add_user(Username, Email, hash_password(Password), Age, Gender)
    except sqlite3.IntegrityError:
        return "Email already exists"
    return "Registration successful"


def login(Email, Password):
    Email = (Email or "").strip()
    if _is_locked(Email):
        return TOO_MANY
    user = get_user(Email)
    stored = user["Password_Hash"] if user else _dummy_hash()
    ok = verify_password(Password or "", stored)
    if user is None or not ok:
        _record_failure(Email)
        return BAD_LOGIN
    _failures.pop(_key(Email), None)
    if needs_rehash(stored):                      # silently upgrade old hashes
        update_password(user["User_ID"], hash_password(Password))
    return {"User_ID": user["User_ID"], "Username": user["Username"], "Email": user["Email"],
            "Age": user["Age"], "Gender": user["Gender"]}


def update_profile(User_ID, Username, Email, Age=None, Gender=None):
    Username, Email = (Username or "").strip(), (Email or "").strip()
    error = _validate_identity(Username, Email) or _validate_profile_fields(Age, Gender)
    if error:
        return error
    existing = get_user(Email)
    if existing and existing["User_ID"] != User_ID:
        return "Email already exists"
    try:
        updated = update_user(User_ID, Username, Email, Age, Gender)
    except sqlite3.IntegrityError:
        return "Email already exists"
    return "Profile updated successfully" if updated else "User not found"


def change_password(User_ID, Current, New):
    user = get_user_by_id(User_ID)
    if user is None:
        return "User not found"
    if not verify_password(Current or "", user["Password_Hash"]):
        return "Current password is incorrect"
    if len(New or "") < 8:
        return "Password must be at least 8 characters"
    if New == Current:
        return "The new password must be different from the current one."
    update_password(User_ID, hash_password(New))
    return "Password changed successfully"


def delete_account(User_ID, Password):
    user = get_user_by_id(User_ID)
    if user is None:
        return "User not found"
    if not verify_password(Password or "", user["Password_Hash"]):
        return "Incorrect password"
    medications.delete_user_files(User_ID)   # remove copied attachments first
    delete_user(User_ID)
    return "Account deleted"
