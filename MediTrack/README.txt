MediTrack
=========
1) Open the MediTrack folder in VS Code (File > Open Folder).
2) Needs Python 3.10+ (tkinter comes with the python.org installer).
3) Run the desktop app (from the MediTrack folder):   python app.py

The database (database/health.db) is created automatically on the first run.
If you have data from an older copy ("Health (4).db"), put that file in the
database folder: it is copied to health.db and upgraded automatically.

Language: use the العربية / English button (login screen and sidebar). The choice is saved in settings.json.

Optional API
------------
  pip install -r requirements.txt
  set JWT_SECRET_KEY to a random string of 32+ characters, then:
  uvicorn main:app --reload        (interactive docs at http://127.0.0.1:8000/docs)

Tests
-----
  python -m unittest discover -s tests -v
  (use a temporary database; your real data is never touched)

Folders
-------
  app.py            Tkinter desktop app
  main.py           FastAPI (uses the same back_end code as the app)
  i18n.py           Arabic / English texts
  back_end/         auth.py (accounts), medications.py (schedules, doses, records),
                    health_measurement.py (vitals), gui_db.py (adapter for the app),
                    db.py / db_functions.py (database helpers)
  database/         schema.sql and health.db
  assets/           hero.png (login picture), icon.png / icon.ico (app icon), icon_small.png
  attachments/      copies of files attached to medical records (created when needed)
  tests/            automatic tests

Notes
-----
* A dose that is not recorded within 2 hours of its time is marked "Missed" automatically
  (checked whenever the dashboard is opened). Nothing is marked before the schedule was created.
* "Taken" cannot be recorded more than 1 hour before the dose time; "Missed" cannot be
  recorded for a dose that has not come yet.
* After 5 wrong passwords for an email, sign-in is blocked for 5 minutes.
* Health data is stored unencrypted in health.db. Keep the folder private / back it up.
