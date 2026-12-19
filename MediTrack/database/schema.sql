PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS USERS (
    User_ID       INTEGER PRIMARY KEY AUTOINCREMENT,
    Username      VARCHAR(255) NOT NULL,
    Email         VARCHAR(255) NOT NULL UNIQUE COLLATE NOCASE,
    Password_Hash VARCHAR(255) NOT NULL,
    Age           INTEGER CHECK (Age IS NULL OR (typeof(Age) = 'integer' AND Age > 0 AND Age < 130)),
    Gender        VARCHAR(20) CHECK (Gender IN ('Male', 'Female', 'Other'))
);

CREATE TABLE IF NOT EXISTS MEDICATIONS (
    Medication_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    Name          VARCHAR(255) NOT NULL UNIQUE COLLATE NOCASE,
    Description   TEXT
);

CREATE TABLE IF NOT EXISTS MEDICATION_SCHEDULE (
    Schedule_ID   INTEGER PRIMARY KEY AUTOINCREMENT,
    User_ID       INTEGER NOT NULL,
    Medication_ID INTEGER NOT NULL,
    Dosage        VARCHAR(100),
    Frequency     VARCHAR(100),
    Start_Date    DATE NOT NULL CHECK (Start_Date IS date(Start_Date)),
    End_Date      DATE CHECK (End_Date IS date(End_Date)),
    Created_At    DATETIME,
    Stopped_At    DATETIME,
    CHECK (End_Date IS NULL OR End_Date >= Start_Date),
    FOREIGN KEY (User_ID)       REFERENCES USERS(User_ID)             ON DELETE CASCADE,
    FOREIGN KEY (Medication_ID) REFERENCES MEDICATIONS(Medication_ID) ON DELETE RESTRICT,
    UNIQUE (Schedule_ID, User_ID, Medication_ID)
);

CREATE TABLE IF NOT EXISTS SCHEDULE_TIMES (
    Schedule_ID INTEGER NOT NULL,
    Intake_Time TEXT NOT NULL CHECK (Intake_Time IS strftime('%H:%M', Intake_Time)),
    PRIMARY KEY (Schedule_ID, Intake_Time),
    FOREIGN KEY (Schedule_ID) REFERENCES MEDICATION_SCHEDULE(Schedule_ID) ON DELETE CASCADE
) WITHOUT ROWID;

CREATE VIEW IF NOT EXISTS V_MEDICATION_SCHEDULE AS
SELECT s.*,
       (SELECT COUNT(*) FROM SCHEDULE_TIMES t WHERE t.Schedule_ID = s.Schedule_ID) AS Dosages_Per_Day,
       (SELECT group_concat(Intake_Time, ',')
          FROM (SELECT Intake_Time FROM SCHEDULE_TIMES t
                 WHERE t.Schedule_ID = s.Schedule_ID ORDER BY Intake_Time)) AS Intake_Times
FROM MEDICATION_SCHEDULE s;

CREATE TABLE IF NOT EXISTS HEALTH_MEASUREMENTS (
    Measurement_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    User_ID        INTEGER NOT NULL,
    Systolic       INTEGER CHECK (Systolic IS NULL OR (typeof(Systolic) = 'integer' AND Systolic BETWEEN 30 AND 300)),
    Diastolic      INTEGER CHECK (Diastolic IS NULL OR (typeof(Diastolic) = 'integer' AND Diastolic BETWEEN 20 AND 200)),
    Blood_Sugar    DECIMAL(5,2) CHECK (Blood_Sugar IS NULL OR (typeof(Blood_Sugar) IN ('integer', 'real') AND Blood_Sugar > 0 AND Blood_Sugar <= 2000)),
    Heart_Rate     INTEGER CHECK (Heart_Rate IS NULL OR (typeof(Heart_Rate) = 'integer' AND Heart_Rate BETWEEN 20 AND 300)),
    Weight         DECIMAL(5,2) CHECK (Weight IS NULL OR (typeof(Weight) IN ('integer', 'real') AND Weight > 0 AND Weight <= 700)),
    Date_Time      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK ((Systolic IS NULL) = (Diastolic IS NULL)),
    CHECK (Systolic IS NULL OR Systolic > Diastolic),
    CHECK (Systolic IS NOT NULL OR Blood_Sugar IS NOT NULL OR Heart_Rate IS NOT NULL OR Weight IS NOT NULL),
    FOREIGN KEY (User_ID) REFERENCES USERS(User_ID) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS MEDICAL_RECORDS (
    Record_ID      INTEGER PRIMARY KEY AUTOINCREMENT,
    User_ID        INTEGER NOT NULL,
    Condition_Name VARCHAR(255) NOT NULL,
    Diagnosis_Date DATE CHECK (Diagnosis_Date IS date(Diagnosis_Date)),
    Doctor_Notes   TEXT,
    Attachments    TEXT,
    FOREIGN KEY (User_ID) REFERENCES USERS(User_ID) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS MEDICATION_HISTORY (
    History_ID          INTEGER PRIMARY KEY AUTOINCREMENT,
    User_ID             INTEGER NOT NULL,
    Medication_ID       INTEGER NOT NULL,
    Schedule_ID         INTEGER NOT NULL,
    Scheduled_Date_Time DATETIME NOT NULL
        CHECK (Scheduled_Date_Time IS strftime('%Y-%m-%d %H:%M', Scheduled_Date_Time)),
    Taken_Date_Time     DATETIME
        CHECK (Taken_Date_Time IS strftime('%Y-%m-%d %H:%M', Taken_Date_Time)
            OR Taken_Date_Time IS strftime('%Y-%m-%d %H:%M:%S', Taken_Date_Time)),
    Status              VARCHAR(20) NOT NULL CHECK (Status IN ('Taken', 'Missed', 'Skipped')),
    CHECK ((Status = 'Taken'  AND Taken_Date_Time IS NOT NULL)
        OR (Status <> 'Taken' AND Taken_Date_Time IS NULL)),
    UNIQUE (Schedule_ID, Scheduled_Date_Time),
    FOREIGN KEY (Schedule_ID, User_ID, Medication_ID)
        REFERENCES MEDICATION_SCHEDULE(Schedule_ID, User_ID, Medication_ID) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sched_user   ON MEDICATION_SCHEDULE(User_ID);
CREATE INDEX IF NOT EXISTS idx_sched_med    ON MEDICATION_SCHEDULE(Medication_ID);
CREATE INDEX IF NOT EXISTS idx_meas_user_dt ON HEALTH_MEASUREMENTS(User_ID, Date_Time);
CREATE INDEX IF NOT EXISTS idx_rec_user     ON MEDICAL_RECORDS(User_ID);
CREATE INDEX IF NOT EXISTS idx_hist_user_dt ON MEDICATION_HISTORY(User_ID, Scheduled_Date_Time);
