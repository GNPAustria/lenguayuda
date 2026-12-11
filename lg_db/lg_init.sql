PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS LG_Roles (
    Role_ID           TEXT PRIMARY KEY,
    Role              TEXT NOT NULL UNIQUE,
    Brief_Description TEXT NOT NULL,
    Min_Temp          REAL NOT NULL CHECK (Min_Temp >= 0.0 AND Min_Temp <= 2.0),
    Max_Temp          REAL NOT NULL CHECK (Max_Temp >= Min_Temp AND Max_Temp <= 2.0),
    Username          TEXT NOT NULL,
    Last_Action       TEXT NOT NULL CHECK (Last_Action IN ('ADD', 'MOD', 'DEL')),
    Timestamp_UTC8    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS LG_ErrorCategory (
    ErrorCat_ID          TEXT PRIMARY KEY,
    ErrorCat_Description TEXT NOT NULL UNIQUE,
    Username             TEXT NOT NULL,
    Last_Action          TEXT NOT NULL CHECK (Last_Action IN ('ADD', 'MOD', 'DEL')),
    Timestamp_UTC8       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS LG_Languages (
    Language_ID       TEXT PRIMARY KEY,
    Language          TEXT NOT NULL UNIQUE,
    Status            TEXT NOT NULL,
    Username          TEXT NOT NULL,
    Last_Action       TEXT NOT NULL CHECK (Last_Action IN ('ADD', 'MOD', 'DEL')),
    Timestamp_UTC8    TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_lg_languages_single_mother_tongue
ON LG_Languages (Status)
WHERE Status = 'MOTHER TONGUE';

CREATE TABLE IF NOT EXISTS LG_Syllabus (
    Syllabus_ID       TEXT PRIMARY KEY,
    Language_ID       TEXT NOT NULL REFERENCES LG_Languages(Language_ID),
    CEFR_Level        TEXT NOT NULL CHECK (CEFR_Level IN ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')),
    Is_Unlocked       INTEGER NOT NULL DEFAULT 0 CHECK (Is_Unlocked IN (0, 1)),
    Unit_Title        TEXT NOT NULL,
    Topic_Summary     TEXT NOT NULL,
    Username          TEXT NOT NULL,
    Last_Action       TEXT NOT NULL CHECK (Last_Action IN ('ADD', 'MOD', 'DEL')),
    Timestamp_UTC8    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS LG_ErrorLogs (
    Error_ID          TEXT PRIMARY KEY,
    Error_Description TEXT NOT NULL,
    ErrorCat_ID       TEXT NOT NULL REFERENCES LG_ErrorCategory(ErrorCat_ID),
    Role_ID           TEXT NOT NULL REFERENCES LG_Roles(Role_ID),
    Syllabus_ID       TEXT NOT NULL REFERENCES LG_Syllabus(Syllabus_ID),
    Temperature_Used  REAL NOT NULL CHECK (Temperature_Used >= 0.0 AND Temperature_Used <= 2.0),
    Username          TEXT NOT NULL,
    Last_Action       TEXT NOT NULL CHECK (Last_Action IN ('ADD')),
    Timestamp_UTC8    TEXT NOT NULL
);