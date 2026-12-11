import random
import sqlite3
import tempfile
from pathlib import Path

from lg_api.lg_db_client import (
    fetch_error_categories,
    fetch_language_context,
    fetch_unlocked_syllabus,
    get_connection,
    insert_error_log,
)
from lg_api.lg_router import route_role_and_temperature

ROOT_DIR = Path(__file__).resolve().parent.parent
DDL_PATH = ROOT_DIR / "lg_db" / "lg_init.sql"


def build_temp_db(tmp_path: Path) -> sqlite3.Connection:
    db_file = tmp_path / "test_lenguayuda.db"
    conn = get_connection(db_file)
    conn.executescript(DDL_PATH.read_text(encoding="utf-8"))

    ts = "2026-12-06T22:15:00+08:00"
    conn.executemany(
        """
        INSERT INTO LG_Roles
        (Role_ID, Role, Brief_Description, Min_Temp, Max_Temp, Username, Last_Action, Timestamp_UTC8)
        VALUES (?, ?, ?, ?, ?, 'gnpaustria', 'ADD', ?)
        """,
        [
            ("ROLE-LING", "APPLIED_LINGUIST", "Grammar and syntax", 0.10, 0.30, ts),
            ("ROLE-CIA", "CIA_FSI_SPECIALIST", "Chunking and drills", 0.30, 0.60, ts),
            ("ROLE-PSY", "EDU_PSYCHOLOGIST", "Calm pacing and load", 0.50, 0.75, ts),
        ],
    )
    conn.executemany(
        """
        INSERT INTO LG_ErrorCategory
        (ErrorCat_ID, ErrorCat_Description, Username, Last_Action, Timestamp_UTC8)
        VALUES (?, ?, 'gnpaustria', 'ADD', ?)
        """,
        [
            ("CAT-SYN", "SYNTAX", ts),
            ("CAT-L1I", "L1_INTERFERENCE", ts),
        ],
    )
    conn.executemany(
        """
        INSERT INTO LG_Languages
        (Language_ID, Language, Status, Username, Last_Action, Timestamp_UTC8)
        VALUES (?, ?, ?, 'gnpaustria', 'ADD', ?)
        """,
        [
            ("LANG-TGL", "Tagalog", "MOTHER TONGUE", ts),
            ("LANG-DEU", "German", "A1-00", ts),
        ],
    )
    conn.execute(
        """
        INSERT INTO LG_Syllabus
        (Syllabus_ID, Language_ID, CEFR_Level, Is_Unlocked, Unit_Title, Topic_Summary, Username, Last_Action, Timestamp_UTC8)
        VALUES ('SYL-DE-A1-01', 'LANG-DEU', 'A1', 1, 'Present Tense', 'Basic word order', 'gnpaustria', 'ADD', ?)
        """,
        (ts,),
    )
    conn.commit()
    return conn


def run_tests() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        conn = build_temp_db(Path(tmp))

        # 1. Verify single MOTHER TONGUE constraint
        try:
            conn.execute(
                """
                INSERT INTO LG_Languages
                (Language_ID, Language, Status, Username, Last_Action, Timestamp_UTC8)
                VALUES ('LANG-ENG', 'English', 'MOTHER TONGUE', 'gnpaustria', 'ADD', '2026-12-06T22:15:00+08:00')
                """
            )
            conn.commit()
            raise AssertionError("Expected duplicate MOTHER TONGUE to fail.")
        except sqlite3.IntegrityError:
            pass

        # 2. Verify language context & unlocked syllabus
        ctx = fetch_language_context(conn)
        assert ctx["mother_tongue"]["Language"] == "Tagalog"
        assert ctx["target_language"]["Language"] == "German"
        unlocked = fetch_unlocked_syllabus(conn)
        assert len(unlocked) == 1 and unlocked[0]["Syllabus_ID"] == "SYL-DE-A1-01"

        # 3. Verify temperature sampling stays inside role bounds
        routed = route_role_and_temperature(conn, slow_pace=False, preferred_role="APPLIED_LINGUIST", rng=random.Random(42))
        assert routed["Role"] == "APPLIED_LINGUIST"
        assert 0.10 <= routed["Temperature_Used"] <= 0.30

        # 4. Verify separate error rows & required ErrorCat_ID
        cats = fetch_error_categories(conn)
        err1 = insert_error_log(conn, "Verb not in second slot", cats["SYNTAX"], routed["Role_ID"], "SYL-DE-A1-01", 0.19)
        err2 = insert_error_log(conn, "Literal Tagalog word order", cats["L1_INTERFERENCE"], routed["Role_ID"], "SYL-DE-A1-01", 0.19)
        conn.commit()
        assert err1["Error_ID"] != err2["Error_ID"]

        try:
            insert_error_log(conn, "Missing category", "", routed["Role_ID"], "SYL-DE-A1-01", 0.19)
            raise AssertionError("Expected missing ErrorCat_ID to fail.")
        except ValueError:
            pass

        conn.close()
    print("Stage 3 core logic and DB constraint checks passed.")


if __name__ == "__main__":
    run_tests()