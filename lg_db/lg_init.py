import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "lenguayuda.db"
SQL_PATH = BASE_DIR / "lg_init.sql"
UTC8 = timezone(timedelta(hours=8))
ACTOR = "gnpaustria"


def now_utc8() -> str:
    return datetime.now(UTC8).isoformat(timespec="seconds")


def init_db() -> None:
    sql_script = SQL_PATH.read_text(encoding="utf-8")
    ts = now_utc8()

    roles = [
        (
            "ROLE-LING",
            "APPLIED_LINGUIST",
            "Analyzes grammar, syntax, morphology, L1 transfer, and register clearly.",
            0.10,
            0.30,
            ACTOR,
            "ADD",
            ts,
        ),
        (
            "ROLE-CIA",
            "CIA_FSI_SPECIALIST",
            "Builds high-frequency survival chunks, substitution drills, and pattern recall.",
            0.30,
            0.60,
            ACTOR,
            "ADD",
            ts,
        ),
        (
            "ROLE-PSY",
            "EDU_PSYCHOLOGIST",
            "Supports unhurried pacing, low cognitive load, dyslexia-friendly clarity, and zero shame.",
            0.50,
            0.75,
            ACTOR,
            "ADD",
            ts,
        ),
    ]

    categories = [
        ("CAT-SYN", "SYNTAX", ACTOR, "ADD", ts),
        ("CAT-MOR", "MORPHOLOGY", ACTOR, "ADD", ts),
        ("CAT-LEX", "LEXICAL_GAP", ACTOR, "ADD", ts),
        ("CAT-L1I", "L1_INTERFERENCE", ACTOR, "ADD", ts),
        ("CAT-ORT", "ORTHOGRAPHY", ACTOR, "ADD", ts),
        ("CAT-PAC", "PACING_LOAD", ACTOR, "ADD", ts),
    ]

    # Dynamic seed from DB rows (no hardcoded prompt strings)
    languages = [
        ("LANG-TGL", "Tagalog", "MOTHER TONGUE", ACTOR, "ADD", ts),
        ("LANG-DEU", "German", "A1-00", ACTOR, "ADD", ts),
    ]

    syllabus_a1 = [
        (
            "SYL-DE-A1-01",
            "LANG-DEU",
            "A1",
            1,
            "Present Tense & Verb-Second (V2) Statements",
            "Subject-verb agreement and finite verb placement in simple German sentences.",
            ACTOR,
            "ADD",
            ts,
        ),
        (
            "SYL-DE-A1-02",
            "LANG-DEU",
            "A1",
            0,
            "Articles & Nominative / Accusative Basics",
            "Definite and indefinite articles (der/die/das, ein/eine) in core objects.",
            ACTOR,
            "ADD",
            ts,
        ),
    ]

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(sql_script)

        conn.executemany(
            """
            INSERT OR IGNORE INTO LG_Roles
            (Role_ID, Role, Brief_Description, Min_Temp, Max_Temp, Username, Last_Action, Timestamp_UTC8)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            roles,
        )

        conn.executemany(
            """
            INSERT OR IGNORE INTO LG_ErrorCategory
            (ErrorCat_ID, ErrorCat_Description, Username, Last_Action, Timestamp_UTC8)
            VALUES (?, ?, ?, ?, ?)
            """,
            categories,
        )

        conn.executemany(
            """
            INSERT OR IGNORE INTO LG_Languages
            (Language_ID, Language, Status, Username, Last_Action, Timestamp_UTC8)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            languages,
        )

        conn.executemany(
            """
            INSERT OR IGNORE INTO LG_Syllabus
            (Syllabus_ID, Language_ID, CEFR_Level, Is_Unlocked, Unit_Title, Topic_Summary, Username, Last_Action, Timestamp_UTC8)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            syllabus_a1,
        )
        conn.commit()

    print(f"Initialized database at {DB_PATH}")


if __name__ == "__main__":
    init_db()