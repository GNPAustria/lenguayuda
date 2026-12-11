import sqlite3
from typing import Any

from lg_api.lg_db_client import fetch_roles


def route_role_and_temperature(
    conn: sqlite3.Connection,
    slow_pace: bool = True,
    dyslexia_mode: bool = False,
    preferred_role: str | None = None,
    consecutive_correct: int = 0,
    consecutive_wrong: int = 0,
) -> dict[str, Any]:
    roles = fetch_roles(conn)
    if not roles:
        raise RuntimeError("LG_Roles table is empty.")

    by_id = {r["Role_ID"]: dict(r) for r in roles}
    chosen_id: str
    reason: str

    if preferred_role and preferred_role in by_id:
        chosen_id = preferred_role
        reason = f"Explicit role override ({preferred_role})."
    elif consecutive_wrong >= 2 and "EDU_PSYCHOLOGIST" in by_id:
        chosen_id = "EDU_PSYCHOLOGIST"
        reason = f"Consecutive wrong streak ({consecutive_wrong}) -> supportive cognitive-load recovery."
    elif consecutive_wrong == 1 and "APPLIED_LINGUIST" in by_id:
        chosen_id = "APPLIED_LINGUIST"
        reason = "Recent error -> targeted structural diagnosis."
    elif slow_pace and "EDU_PSYCHOLOGIST" in by_id:
        chosen_id = "EDU_PSYCHOLOGIST"
        reason = "Supportive pacing enabled -> low-pressure educational psychologist guidance."
    elif consecutive_correct >= 3 and "CIA_FSI_SPECIALIST" in by_id:
        chosen_id = "CIA_FSI_SPECIALIST"
        reason = f"Consecutive correct streak ({consecutive_correct}) -> brisk FSI-style active recall."
    else:
        chosen_id = "APPLIED_LINGUIST" if "APPLIED_LINGUIST" in by_id else roles[0]["Role_ID"]
        reason = "Standard balanced CEFR evaluation."

    cfg = by_id[chosen_id]
    min_t = float(cfg["Min_Temp"])
    max_t = float(cfg["Max_Temp"])

    if dyslexia_mode:
        temp = min_t
    elif chosen_id == "CIA_FSI_SPECIALIST" and consecutive_correct >= 3:
        temp = round(min(max_t, min_t + (max_t - min_t) * 0.65), 2)
    else:
        temp = round((min_t + max_t) / 2.0, 2)

    cfg["Temperature_Used"] = temp
    cfg["Routing_Reason"] = reason
    return cfg