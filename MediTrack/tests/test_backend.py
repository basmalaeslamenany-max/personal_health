"""Run from the MediTrack folder:  python -m unittest discover -s tests -v
Uses a temporary database and attachments folder; your real data is never touched."""
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from back_end import auth, db, db_functions, health_measurement as hm, medications as med


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self._old = (db.DB_PATH, med.ATTACH_DIR, med.APP_DIR)
        db.DB_PATH = root / "test.db"
        med.APP_DIR, med.ATTACH_DIR = root, root / "attachments"
        db.initialize_database()
        auth._failures.clear()
        self.uid = self.make_user("a@test.com")
        self.other = self.make_user("b@test.com")

    def tearDown(self):
        db.DB_PATH, med.ATTACH_DIR, med.APP_DIR = self._old
        self.tmp.cleanup()

    def make_user(self, email):
        self.assertEqual(auth.register("User", email, "password123"), "Registration successful")
        return auth.login(email, "password123")["User_ID"]

    def schedule(self, name="Panadol", times=("08:00",), start=None, end=None, uid=None):
        return med.create_schedule(uid or self.uid, name, "500 mg", "daily", list(times),
                                   start or date.today().isoformat(), end)


class AuthTests(Base):
    def test_register_validation(self):
        self.assertEqual(auth.register("X", "not-an-email", "password123"),
                         "Please enter a valid email address")
        self.assertEqual(auth.register("X", "c@test.com", "short"),
                         "Password must be at least 8 characters")
        self.assertEqual(auth.register("X", "A@TEST.com", "password123"), "Email already exists")

    def test_login_message_is_the_same_for_unknown_email_and_wrong_password(self):
        self.assertEqual(auth.login("nobody@test.com", "password123"), auth.BAD_LOGIN)
        self.assertEqual(auth.login("a@test.com", "wrong-password"), auth.BAD_LOGIN)

    def test_lock_out_after_repeated_failures(self):
        for _ in range(auth.MAX_ATTEMPTS):
            auth.login("a@test.com", "wrong-password")
        self.assertEqual(auth.login("a@test.com", "password123"), auth.TOO_MANY)

    def test_old_hash_still_works_and_is_upgraded(self):
        salt = "abc123"
        legacy = salt + "$" + auth._pbkdf2("password123", salt, auth.LEGACY_ITERATIONS)
        with db.session() as conn:
            conn.execute("UPDATE USERS SET Password_Hash=? WHERE User_ID=?", (legacy, self.uid))
        self.assertIsInstance(auth.login("a@test.com", "password123"), dict)
        stored = db_functions.get_user_by_id(self.uid)["Password_Hash"]
        self.assertTrue(stored.startswith("pbkdf2_sha256$"))
        self.assertIsInstance(auth.login("a@test.com", "password123"), dict)

    def test_change_password_and_delete_account(self):
        self.assertEqual(auth.change_password(self.uid, "nope", "newpassword1"),
                         "Current password is incorrect")
        self.assertEqual(auth.change_password(self.uid, "password123", "newpassword1"),
                         "Password changed successfully")
        self.assertEqual(auth.login("a@test.com", "password123"), auth.BAD_LOGIN)
        self.assertIsInstance(auth.login("a@test.com", "newpassword1"), dict)
        self.assertEqual(auth.delete_account(self.uid, "wrong"), "Incorrect password")
        self.assertEqual(auth.delete_account(self.uid, "newpassword1"), "Account deleted")
        self.assertIsNone(db_functions.get_user_by_id(self.uid))

    def test_profile_update_rejects_taken_email(self):
        self.assertEqual(auth.update_profile(self.uid, "U", "b@test.com"), "Email already exists")
        self.assertEqual(auth.update_profile(self.uid, "U", "a@test.com", 30, "Female"),
                         "Profile updated successfully")


class ScheduleTests(Base):
    def test_create_edit_delete(self):
        sid = self.schedule(times=("08:00", "20:00"))
        row = med.get_schedule(self.uid, sid)
        self.assertEqual(row["Intake_Times"], "08:00,20:00")
        med.update_schedule(self.uid, sid, "250 mg", "twice", ["09:30"],
                            date.today().isoformat(), None)
        row = med.get_schedule(self.uid, sid)
        self.assertEqual((row["Dosage"], row["Intake_Times"]), ("250 mg", "09:30"))
        med.delete_schedule(self.uid, sid)
        with self.assertRaises(ValueError):
            med.get_schedule(self.uid, sid)

    def test_validation(self):
        today = date.today().isoformat()
        for args in [("", "d", "f", ["08:00"], today), ("A", "x" * 101, "f", ["08:00"], today),
                     ("A", "d", "f", ["8am"], today), ("A", "d", "f", ["08:00", "08:00"], today),
                     ("A", "d", "f", [], today), ("A", "d", "f", ["08:00"], "2026-13-01")]:
            with self.assertRaises(ValueError):
                med.create_schedule(self.uid, *args)
        with self.assertRaises(ValueError):
            med.create_schedule(self.uid, "A", "d", "f", ["08:00"], today, "2000-01-01")

    def test_stopping_an_upcoming_schedule_removes_it_instead_of_crashing(self):
        future = (date.today() + timedelta(days=5)).isoformat()
        sid = self.schedule("Aspirin", start=future)
        self.assertEqual(med.stop_schedule(self.uid, sid), "removed")
        self.assertEqual(len(med.list_schedules(self.uid)), 0)

    def test_stopping_an_active_schedule_keeps_history(self):
        sid = self.schedule()
        self.assertEqual(med.stop_schedule(self.uid, sid), "stopped")
        row = med.get_schedule(self.uid, sid)
        self.assertEqual(row["End_Date"], date.today().isoformat())
        self.assertTrue(row["Stopped_At"])                       # shows as "Stopped"
        self.assertEqual(med.active_count(self.uid), 0)
        with self.assertRaises(ValueError):
            med.stop_schedule(self.uid, sid)                     # already stopped
        with self.assertRaises(ValueError):
            med.stop_schedule(self.other, sid)

    def test_stop_hides_later_doses_today_and_editing_reactivates(self):
        moment = datetime.now() + timedelta(hours=2)
        if moment.date() != date.today():
            self.skipTest("too close to midnight for this check")
        t = moment.strftime("%H:%M")
        sid = self.schedule(times=(t,))
        self.assertEqual(len(med.todays_doses(self.uid)), 1)
        med.stop_schedule(self.uid, sid)
        self.assertEqual(med.todays_doses(self.uid), [])         # not due yet -> gone
        with self.assertRaises(ValueError):
            med.record_dose(self.uid, sid, t, "Skipped")
        med.update_schedule(self.uid, sid, "d", "f", [t], date.today().isoformat(), None)
        self.assertEqual(len(med.todays_doses(self.uid)), 1)     # edit = active again
        self.assertEqual(med.active_count(self.uid), 1)

    def test_other_user_cannot_touch_my_schedule(self):
        sid = self.schedule()
        for call in (lambda: med.delete_schedule(self.other, sid),
                     lambda: med.update_schedule(self.other, sid, "d", "f", ["08:00"],
                                                 date.today().isoformat())):
            with self.assertRaises(ValueError):
                call()


class DoseTests(Base):
    def _time_in(self, minutes):
        moment = datetime.now() + timedelta(minutes=minutes)
        if moment.date() != date.today():
            self.skipTest("too close to midnight for this check")
        return moment.strftime("%H:%M")

    def test_cannot_mark_future_dose_missed_or_far_too_early_taken(self):
        t = self._time_in(180)
        sid = self.schedule(times=(t,))
        with self.assertRaises(ValueError):
            med.record_dose(self.uid, sid, t, "Missed")
        with self.assertRaises(ValueError):
            med.record_dose(self.uid, sid, t, "Taken")
        med.record_dose(self.uid, sid, t, "Skipped")          # allowed

    def test_taking_a_dose_slightly_early_is_fine_and_can_be_changed(self):
        t = self._time_in(30)
        sid = self.schedule(times=(t,))
        med.record_dose(self.uid, sid, t, "Taken")
        self.assertEqual(med.todays_doses(self.uid)[0]["status"], "Taken")
        med.record_dose(self.uid, sid, t, "Skipped")
        self.assertEqual(med.todays_doses(self.uid)[0]["status"], "Skipped")

    def test_other_user_cannot_record_my_dose(self):
        t = self._time_in(30)
        sid = self.schedule(times=(t,))
        with self.assertRaises(ValueError):
            med.record_dose(self.other, sid, t, "Taken")

    def test_past_doses_become_missed_but_not_before_the_schedule_existed(self):
        start = (date.today() - timedelta(days=3)).isoformat()
        sid = self.schedule(times=("08:00",), start=start)
        long_ago = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d %H:%M:%S")
        with db.session() as conn:
            conn.execute("UPDATE MEDICATION_SCHEDULE SET Created_At=?", (long_ago,))
        med.mark_overdue_as_missed(self.uid)
        with db.session() as conn:
            missed = conn.execute("SELECT COUNT(*) FROM MEDICATION_HISTORY WHERE Status='Missed'"
                                  ).fetchone()[0]
        self.assertGreaterEqual(missed, 3)
        self.assertEqual(med.adherence(self.uid, 7)[0], 0)
        # a schedule created just now must NOT get retroactive misses for earlier today
        self.schedule("New", times=("00:01",))
        with db.session() as conn:
            n = conn.execute("SELECT COUNT(*) FROM MEDICATION_HISTORY h JOIN MEDICATIONS m "
                             "ON m.Medication_ID=h.Medication_ID WHERE m.Name='New'").fetchone()[0]
        med.mark_overdue_as_missed(self.uid)
        with db.session() as conn:
            after = conn.execute("SELECT COUNT(*) FROM MEDICATION_HISTORY h JOIN MEDICATIONS m "
                                 "ON m.Medication_ID=h.Medication_ID WHERE m.Name='New'").fetchone()[0]
        self.assertEqual(n, after)
        self.assertEqual(after, 0)

    def test_recorded_doses_are_never_overwritten_by_auto_missed(self):
        start = (date.today() - timedelta(days=1)).isoformat()
        sid = self.schedule(times=("08:00",), start=start)
        with db.session() as conn:
            conn.execute("UPDATE MEDICATION_SCHEDULE SET Created_At='2000-01-01 00:00:00'")
            yesterday = (date.today() - timedelta(days=1)).isoformat()
            conn.execute("INSERT INTO MEDICATION_HISTORY (User_ID, Medication_ID, Schedule_ID, "
                         "Scheduled_Date_Time, Taken_Date_Time, Status) "
                         "SELECT User_ID, Medication_ID, Schedule_ID, ?, ?, 'Taken' "
                         "FROM MEDICATION_SCHEDULE", (yesterday + " 08:00", yesterday + " 08:05:00"))
        med.mark_overdue_as_missed(self.uid)
        with db.session() as conn:
            status = conn.execute("SELECT Status FROM MEDICATION_HISTORY WHERE "
                                  "Scheduled_Date_Time=?", (yesterday + " 08:00",)).fetchone()[0]
        self.assertEqual(status, "Taken")

    def test_next_pending_prefers_upcoming_then_overdue(self):
        doses = [{"status": "Pending", "time": "00:00"}, {"status": "Taken", "time": "12:00"},
                 {"status": "Pending", "time": "23:59"}]
        self.assertEqual(med.next_pending(doses)["time"], "23:59")
        self.assertEqual(med.next_pending(doses[:1])["time"], "00:00")
        self.assertIsNone(med.next_pending([]))


class VitalsTests(Base):
    def test_add_edit_delete_and_backfill(self):
        mid = hm.add_measurement(self.uid, "120", "80", "", "72", "")
        hm.add_measurement(self.uid, blood_sugar="110.5", date_time="2025-01-02 08:30")
        rows = hm.get_measurements(self.uid)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[-1]["Date_Time"], "2025-01-02 08:30:00")
        hm.update_measurement(self.uid, mid, "130", "85", "", "70", "", None)
        self.assertEqual(hm.get_latest_measurements(self.uid)["Blood_Pressure"]["Systolic"], 130)
        hm.delete_measurement(self.uid, mid)
        with self.assertRaises(ValueError):
            hm.delete_measurement(self.uid, mid)

    def test_validation(self):
        for args in [("", "", "", "", ""), ("120", "", "", "", ""), ("80", "120", "", "", ""),
                     ("120.5", "80", "", "", ""), ("abc", "", "", "", ""), ("", "", "0", "", ""),
                     ("", "", "", "500", ""), ("", "", "nan", "", "")]:
            with self.assertRaises(ValueError, msg=args):
                hm.add_measurement(self.uid, *args)
        future = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d %H:%M")
        with self.assertRaises(ValueError):
            hm.add_measurement(self.uid, weight="70", date_time=future)
        with self.assertRaises(ValueError):
            hm.add_measurement(self.uid, weight="70", date_time="yesterday")

    def test_users_are_isolated(self):
        mid = hm.add_measurement(self.uid, weight="70")
        with self.assertRaises(ValueError):
            hm.update_measurement(self.other, mid, "", "", "", "", "80")
        with self.assertRaises(ValueError):
            hm.delete_measurement(self.other, mid)

    def test_dashboard_history_and_summary(self):
        hm.add_measurement(self.uid, blood_sugar="100")
        hm.add_measurement(self.uid, blood_sugar="120")
        self.assertEqual(len(hm.get_dashboard_data(self.uid)["glucose_chart"]), 2)
        self.assertEqual(len(hm.get_measurement_history(self.uid, 30)), 2)
        self.assertEqual(hm.get_health_summary(self.uid, 30)["Blood_Sugar"]["average"], 110.0)
        with self.assertRaises(ValueError):
            hm.get_health_summary(self.uid, "x; DROP TABLE USERS")


class RecordTests(Base):
    def test_add_update_delete_with_attachment(self):
        source = Path(self.tmp.name) / "report.pdf"
        source.write_text("hello")
        stored = med.prepare_attachment(str(source))
        self.assertTrue(stored.startswith("attachments/"))
        self.assertTrue(med.resolve_attachment(stored).is_file())
        self.assertEqual(med.prepare_attachment(stored), stored)          # already stored
        rid = med.add_record(self.uid, "Diabetes", "2020-01-05", "notes", stored)
        med.update_record(self.uid, rid, "Diabetes T2", "2020-01-05", "n2", None)
        self.assertFalse(med.resolve_attachment(stored).is_file())        # old copy cleaned up
        stored2 = med.prepare_attachment(str(source))
        med.update_record(self.uid, rid, "Diabetes T2", None, None, stored2)
        med.delete_record(self.uid, rid)
        self.assertFalse(med.resolve_attachment(stored2).is_file())
        self.assertEqual(med.list_records(self.uid), [])

    def test_validation_and_isolation(self):
        for args in [("", None, None, None), ("C", "2020-99-99", None, None),
                     ("C" * 256, None, None, None)]:
            with self.assertRaises(ValueError):
                med.add_record(self.uid, *args)
        with self.assertRaises(ValueError):
            med.prepare_attachment("/no/such/file.pdf")
        rid = med.add_record(self.uid, "Asthma", None, None, None)
        with self.assertRaises(ValueError):
            med.delete_record(self.other, rid)
        with self.assertRaises(ValueError):
            med.update_record(self.other, rid, "X", None, None, None)

    def test_account_deletion_removes_attachment_files(self):
        source = Path(self.tmp.name) / "scan.png"
        source.write_text("x")
        stored = med.prepare_attachment(str(source))
        med.add_record(self.uid, "Cond", None, None, stored)
        self.assertEqual(auth.delete_account(self.uid, "password123"), "Account deleted")
        self.assertFalse(med.resolve_attachment(stored).is_file())

    def test_shared_attachment_path_is_not_deleted_while_someone_else_uses_it(self):
        source = Path(self.tmp.name) / "scan.png"
        source.write_text("x")
        stored = med.prepare_attachment(str(source))
        mine = med.add_record(self.uid, "Cond", None, None, stored)
        med.add_record(self.other, "Cond", None, None, stored)   # e.g. a path copied via the API
        med.delete_record(self.uid, mine)
        self.assertTrue(med.resolve_attachment(stored).is_file())


class MigrationTests(unittest.TestCase):
    def test_old_database_gets_created_at_column(self):
        with tempfile.TemporaryDirectory() as folder:
            old_path = db.DB_PATH
            db.DB_PATH = Path(folder) / "old.db"
            try:
                schema = db.SCHEMA_PATH.read_text(encoding="utf-8").replace(
                    "    Created_At    DATETIME,\n", "")
                with sqlite3.connect(db.DB_PATH) as conn:
                    conn.executescript(schema)
                db.initialize_database()
                with sqlite3.connect(db.DB_PATH) as conn:
                    cols = [r[1] for r in conn.execute("PRAGMA table_info(MEDICATION_SCHEDULE)")]
                self.assertIn("Created_At", cols)
            finally:
                db.DB_PATH = old_path


class ApiTests(Base):
    @classmethod
    def setUpClass(cls):
        os.environ["JWT_SECRET_KEY"] = "x" * 40
        try:
            from fastapi.testclient import TestClient
            import main
        except ImportError:                                   # API libraries not installed
            raise unittest.SkipTest("fastapi / httpx not installed")
        cls.client = TestClient(main.app)

    def test_end_to_end(self):
        c = self.client
        body = {"Username": "Sara", "Email": "sara@test.com", "Password": "password123"}
        self.assertEqual(c.post("/register", json=body).status_code, 201)
        self.assertEqual(c.post("/register", json=body).status_code, 409)
        self.assertEqual(c.post("/login", json={"Email": "sara@test.com",
                                                "Password": "bad"}).status_code, 401)
        token = c.post("/login", json={"Email": "sara@test.com",
                                       "Password": "password123"}).json()["access_token"]
        h = {"Authorization": f"Bearer {token}"}
        self.assertEqual(c.get("/profile").status_code, 401)
        future = (date.today() + timedelta(days=4)).isoformat()
        sid = c.post("/medication-schedules", headers=h, json={
            "Name": "Aspirin", "Intake_Times": ["09:00"], "Start_Date": future}).json()["Schedule_ID"]
        self.assertEqual(c.post(f"/medication-schedules/{sid}/stop", headers=h).status_code, 200)
        sid = c.post("/medication-schedules", headers=h, json={
            "Name": "Aspirin", "Intake_Times": ["09:00"],
            "Start_Date": date.today().isoformat()}).json()["Schedule_ID"]
        r = c.put(f"/medication-schedules/{sid}", headers=h, json={
            "Dosage": "100 mg", "Intake_Times": ["10:00", "22:00"],
            "Start_Date": date.today().isoformat()})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(c.put("/medication-schedules/9999", headers=h, json={
            "Intake_Times": ["10:00"], "Start_Date": future}).status_code, 404)
        self.assertEqual(c.get("/medication-doses/today", headers=h).status_code, 200)
        self.assertEqual(c.post("/vitals", headers=h, json={"Blood_Sugar": 100}).status_code, 201)
        self.assertEqual(c.post("/vitals", headers=h, json={"Heart_Rate": 5}).status_code, 422)
        self.assertEqual(c.get("/vitals/summary?days=7", headers=h).status_code, 200)
        self.assertEqual(c.get("/vitals/summary?days=0", headers=h).status_code, 422)
        self.assertEqual(c.get("/dashboard", headers=h).status_code, 200)
        rid = c.post("/medical-records", headers=h, json={"Condition_Name": "Asthma"}
                     ).json()["Record_ID"]
        self.assertEqual(c.put(f"/medical-records/{rid}", headers=h, json={
            "Condition_Name": "Asthma II"}).status_code, 200)
        self.assertEqual(c.delete(f"/medical-records/{rid}", headers=h).status_code, 204)
        self.assertEqual(c.post("/profile/password", headers=h, json={
            "Current_Password": "password123", "New_Password": "password456"}).status_code, 200)
        self.assertEqual(c.request("DELETE", "/profile", headers=h,
                                   json={"Password": "password456"}).status_code, 204)


if __name__ == "__main__":
    unittest.main()
