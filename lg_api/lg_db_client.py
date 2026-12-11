import sqlite3
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "lg_db" / "lenguayuda.db"
UTC8 = timezone(timedelta(hours=8))
DEFAULT_ACTOR = "gnpaustria"


def now_utc8() -> str:
    return datetime.now(UTC8).isoformat(timespec="seconds")


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def fetch_roles(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT Role_ID, Role, Brief_Description, Min_Temp, Max_Temp FROM LG_Roles ORDER BY Role_ID"
    ).fetchall()
    return [dict(r) for r in rows]


def fetch_error_categories(conn: sqlite3.Connection) -> dict[str, str]:
    """Returns mapping of ErrorCat_Description -> ErrorCat_ID."""
    rows = conn.execute(
        "SELECT ErrorCat_ID, ErrorCat_Description FROM LG_ErrorCategory ORDER BY ErrorCat_ID"
    ).fetchall()
    return {r["ErrorCat_Description"]: r["ErrorCat_ID"] for r in rows}


def fetch_language_context(conn: sqlite3.Connection) -> dict[str, Any]:
    mother = conn.execute(
        "SELECT Language_ID, Language, Status FROM LG_Languages WHERE Status = 'MOTHER TONGUE' LIMIT 1"
    ).fetchone()
    target = conn.execute(
        """
        SELECT Language_ID, Language, Status
        FROM LG_Languages
        WHERE Status != 'MOTHER TONGUE'
        ORDER BY Language_ID
        LIMIT 1
        """
    ).fetchone()

    return {
        "mother_tongue": dict(mother) if mother else None,
        "target_language": dict(target) if target else None,
    }


def fetch_unlocked_syllabus(conn: sqlite3.Connection, language_id: str | None = None) -> list[dict[str, Any]]:
    if language_id:
        rows = conn.execute(
            """
            SELECT Syllabus_ID, Language_ID, CEFR_Level, Is_Unlocked, Unit_Title, Topic_Summary
            FROM LG_Syllabus
            WHERE Is_Unlocked = 1 AND Language_ID = ?
            ORDER BY Syllabus_ID
            """,
            (language_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT Syllabus_ID, Language_ID, CEFR_Level, Is_Unlocked, Unit_Title, Topic_Summary
            FROM LG_Syllabus
            WHERE Is_Unlocked = 1
            ORDER BY Syllabus_ID
            """
        ).fetchall()
    return [dict(r) for r in rows]


def fetch_syllabus_item(conn: sqlite3.Connection, syllabus_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT Syllabus_ID, Language_ID, CEFR_Level, Is_Unlocked, Unit_Title, Topic_Summary
        FROM LG_Syllabus
        WHERE Syllabus_ID = ?
        """,
        (syllabus_id,),
    ).fetchone()
    return dict(row) if row else None

def advance_target_proficiency(
    conn: sqlite3.Connection,
    step: int = 1,
    username: str = DEFAULT_ACTOR,
    timestamp_utc8: str | None = None,
) -> str:
    """
    Increments the numeric sub-score of the target language Status (e.g., A1-00 -> A1-01)
    up to <LEVEL>-99, where the mock CEFR exam milestone triggers.
    """
    row = conn.execute(
        """
        SELECT Language_ID, Status
        FROM LG_Languages
        WHERE Status != 'MOTHER TONGUE'
        ORDER BY Language_ID
        LIMIT 1
        """
    ).fetchone()
    if not row:
        return "A1-00"

    lang_id = row["Language_ID"]
    current_status = str(row["Status"] or "A1-00").strip()
    parts = current_status.split("-")
    if len(parts) != 2 or not parts[1].isdigit():
        return current_status

    level_prefix = parts[0].upper()
    current_num = int(parts[1])
    next_num = min(99, current_num + max(1, int(step)))
    next_status = f"{level_prefix}-{next_num:02d}"

    if next_status != current_status:
        ts = timestamp_utc8 or now_utc8()
        conn.execute(
            """
            UPDATE LG_Languages
            SET Status = ?, Username = ?, Last_Action = 'MOD', Timestamp_UTC8 = ?
            WHERE Language_ID = ?
            """,
            (next_status, username, ts, lang_id),
        )
    return next_status

def count_recent_errors(conn: sqlite3.Connection, minutes: int = 60) -> int:
    cutoff = (datetime.now(UTC8) - timedelta(minutes=minutes)).isoformat(timespec="seconds")
    row = conn.execute(
        """
        SELECT COUNT(*) AS cnt
        FROM LG_ErrorLogs
        WHERE Timestamp_UTC8 >= ?
        """,
        (cutoff,),
    ).fetchone()
    return int(row["cnt"]) if row else 0


def insert_error_log(
    conn: sqlite3.Connection,
    error_description: str,
    error_cat_id: str,
    role_id: str,
    syllabus_id: str,
    temperature_used: float,
    username: str = DEFAULT_ACTOR,
    timestamp_utc8: str | None = None,
) -> dict[str, Any]:
    if not error_description or not error_description.strip():
        raise ValueError("Error_Description cannot be empty.")
    if not error_cat_id:
        raise ValueError("ErrorCat_ID is required for LG_ErrorLogs.")

    ts = timestamp_utc8 or now_utc8()
    err_id = f"ERR-{uuid.uuid4().hex[:8].upper()}"
    temp_val = round(float(temperature_used), 2)

    conn.execute(
        """
        INSERT INTO LG_ErrorLogs
        (Error_ID, Error_Description, ErrorCat_ID, Role_ID, Syllabus_ID, Temperature_Used, Username, Last_Action, Timestamp_UTC8)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'ADD', ?)
        """,
        (
            err_id,
            error_description.strip(),
            error_cat_id,
            role_id,
            syllabus_id,
            temp_val,
            username,
            ts,
        ),
    )

    return {
        "Error_ID": err_id,
        "Error_Description": error_description.strip(),
        "ErrorCat_ID": error_cat_id,
        "Role_ID": role_id,
        "Syllabus_ID": syllabus_id,
        "Temperature_Used": temp_val,
        "Username": username,
        "Last_Action": "ADD",
        "Timestamp_UTC8": ts,
    }


def fetch_recent_error_logs(conn: sqlite3.Connection, limit: int = 25) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            e.Error_ID,
            e.Error_Description,
            c.ErrorCat_Description AS Error_Category,
            r.Role,
            e.Syllabus_ID,
            e.Temperature_Used,
            e.Username,
            e.Last_Action,
            e.Timestamp_UTC8
        FROM LG_ErrorLogs e
        JOIN LG_ErrorCategory c ON e.ErrorCat_ID = c.ErrorCat_ID
        JOIN LG_Roles r ON e.Role_ID = r.Role_ID
        ORDER BY e.Timestamp_UTC8 DESC, e.Error_ID DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]