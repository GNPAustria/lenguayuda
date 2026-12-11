import json
import sqlite3
import time
from typing import Any

import requests

from lg_api.lg_db_client import (
    DEFAULT_ACTOR,
    advance_target_proficiency,
    count_recent_errors,
    fetch_error_categories,
    fetch_language_context,
    fetch_syllabus_item,
    insert_error_log,
    now_utc8,
)
from lg_api.lg_router import route_role_and_temperature

OLLAMA_GENERATE_URL = "http://127.0.0.1:11434/api/generate"
DEFAULT_MODEL = "gemma4:latest"


def build_prompts(
    role_cfg: dict[str, Any],
    mother_tongue: str,
    target_language_status: str,
    syllabus_item: dict[str, Any],
    category_names: list[str],
    prompt_text: str,
    user_response: str,
    dyslexia_mode: bool,
    recent_error_count: int,
    cefr_band: str = "A1",
) -> tuple[str, str]:
    if recent_error_count >= 2:
        scaffolding_rule = (
            "Pattern alert: Learner has multiple recent errors. Give a concise 2-sentence step-by-step "
            "explainer anchored to Tagalog and German case/V2 structure, and note curve adaptation."
        )
    elif recent_error_count == 1:
        scaffolding_rule = (
            "Keep 'feedback' to 1 short sentence, and put a concise 1-2 sentence grammar explainer in 'explainer' if incorrect."
        )
    else:
        scaffolding_rule = (
            "Do NOT over-explain; keep 'feedback' to 1 short sentence (max 18 words), and 'explainer' to max 2 short sentences if incorrect."
        )

    pacing_rule = (
        "Use short sentences and uncluttered wording."
        if dyslexia_mode
        else "Be concise and direct."
    )

    cefr_rule = (
        f"Active CEFR band: {cefr_band}. Keep expectations, vocabulary, and grammar strictly within "
        f"{cefr_band} (or gentle {cefr_band} reinforcement if reviewing basics); do not introduce higher-level structures."
    )

    system_prompt = (
        f"You are {role_cfg['Role']} ({role_cfg['Brief_Description']}). "
        f"L1 anchor: {mother_tongue}. Target: {target_language_status}.\n"
        "Rules:\n"
        "1. Language check & spelling: Accept learner German. Only accept ae/oe/ue as keyboard substitutes "
        "for words that genuinely spell with ä/ö/ü (e.g., 'fuer' for 'für'); NEVER suggest adding an umlaut "
        "or 'e' to plain a/o/u words like 'Hund' or 'Buch'. Keep 'besser' with 'ss' after a short vowel. "
        "Set \"is_target_language\": false ONLY if the response is in another language (like pure English or Tagalog) with no German attempt.\n"
        "2. Judge whether the German response is grammatically and contextually 'is_correct' (boolean) for the target sentence.\n"
        "3. Never shame or rush the learner. " + pacing_rule + " " + cefr_rule + "\n"
        "4. " + scaffolding_rule + "\n"
        f"5. Error categories: {', '.join(category_names)}.\n"
        "6. Output ONLY compact, valid JSON with short string values:\n"
        '{"is_target_language": true, "is_correct": false, "feedback": "short summary", '
        '"explainer": "concise grammar breakdown", "curve_note": "", '
        '"errors": [{"category": "CATEGORY_NAME", "description": "concise error note"}]}'
    )

    user_prompt = (
        f"Unit: {syllabus_item['Syllabus_ID']} ({syllabus_item['Unit_Title']})\n"
        f"Target: {prompt_text}\n"
        f"Input: {user_response}"
    )
    return system_prompt, user_prompt


def call_ollama_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    model: str = DEFAULT_MODEL,
    ollama_url: str = OLLAMA_GENERATE_URL,
    timeout_sec: int = 15,
) -> tuple[dict[str, Any], int]:
    payload = {
        "model": model,
        "system": system_prompt,
        "prompt": user_prompt,
        "format": "json",
        "stream": False,
        "think": False,
        "keep_alive": "30m",
        "options": {
            "temperature": temperature,
            "num_ctx": 1024,
            "num_predict": 420,
        },
    }
    t0 = time.perf_counter()
    response = requests.post(ollama_url, json=payload, timeout=timeout_sec)
    response.raise_for_status()
    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    body = response.json()
    raw_response = body.get("response")
    if not isinstance(raw_response, str) or not raw_response.strip():
        raise RuntimeError("Empty response returned by local model.")

    try:
        parsed = json.loads(raw_response)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Model output truncated or malformed JSON: {exc.msg}") from exc

    if not isinstance(parsed, dict):
        raise RuntimeError("Model JSON payload was not a JSON object.")
    return parsed, elapsed_ms

def generate_next_prompt(
    conn: sqlite3.Connection,
    syllabus_id: str,
    cefr_band: str = "A1",
    step_index: int = 0,
    seen_prompts: list[str] | None = None,
    recent_introduced: list[str] | None = None,
    model: str = DEFAULT_MODEL,
) -> dict[str, Any]:
    syl = fetch_syllabus_item(conn, syllabus_id)
    if not syl or int(syl["Is_Unlocked"]) != 1:
        raise ValueError(f"Syllabus_ID '{syllabus_id}' is not found or not unlocked.")

    lang_ctx = fetch_language_context(conn)
    l1_name = (lang_ctx["mother_tongue"] or {}).get("Language", "Tagalog")
    target = lang_ctx["target_language"] or {}
    l2_name = target.get("Language", "German")

    # 3-step pedagogical wave: Word+Article -> Phrase/Chunk -> Full Sentence incorporating prior items
    stage_cycle = ["word", "phrase", "sentence"]
    stage = stage_cycle[step_index % 3]

    seen_list = [s.strip() for s in (seen_prompts or []) if s.strip()][-25:]
    vocab_bank = [v.strip() for v in (recent_introduced or []) if v.strip()][-8:]

    if stage == "word":
        stage_rule = (
            "Generate 1 single everyday German noun WITH its definite article (der / die / das) "
            "or 1 core verb/adjective, asked in English (e.g., 'the table (with definite article)')."
        )
    elif stage == "phrase":
        stage_rule = (
            "Generate 1 short functional German phrase or Redemittel (2-4 words, e.g., time/place chunk), "
            "asked in English."
        )
    else:
        incorporation_hint = (
            f" Incorporate at least one of these recently introduced German words/chunks into the target German sentence: {', '.join(vocab_bank)}."
            if vocab_bank
            else ""
        )
        stage_rule = (
            "Generate 1 complete, natural A1/active-CEFR sentence to translate into German."
            + incorporation_hint
        )

    system_prompt = (
        f"You are a CEFR {cefr_band} {l2_name} curriculum designer for a {l1_name} + English speaker.\n"
        f"Unit: {syl['Unit_Title']} ({syl['Topic_Summary']}).\n"
        f"Active CEFR band: {cefr_band}. Stay strictly within {cefr_band} grammar and vocabulary.\n"
        f"Task: {stage_rule}\n"
        f"Do NOT repeat any of these already-seen prompts: {json.dumps(seen_list, ensure_ascii=False)}\n"
        "Output ONLY valid JSON matching this exact schema:\n"
        '{"kind": "Word + Article | Phrase / Chunk | Sentence (V2)", '
        '"prompt": "English prompt for learner", '
        '"target_german_anchor": "canonical German word/phrase/sentence", '
        '"instruction": "1 short English instruction line", '
        '"natural": "Tagalog: ... · English: ...", '
        '"bridgeEn": "[1: ...] + [2: ...]", '
        '"bridgeTl": "[1: ...] + [2: ...]", '
        '"cases": [{"de": "Nominativ", "role": "...", "tl": "...", "en": "..."}], '
        '"note": "1 concise grammar/spelling tip"}'
    )

    user_prompt = f"Create next {stage} prompt (step {step_index + 1}) for {syllabus_id} at CEFR {cefr_band}."
    parsed, _ = call_ollama_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=0.55,
        model=model,
        timeout_sec=20,
    )

    return {
        "id": f"DYN-{syllabus_id}-{step_index + 1}",
        "stage": stage,
        "kind": str(parsed.get("kind") or ("Word + Article" if stage == "word" else "Phrase / Chunk" if stage == "phrase" else "Sentence (V2)")),
        "prompt": str(parsed.get("prompt") or "the water (with definite article)").strip(),
        "target_german_anchor": str(parsed.get("target_german_anchor") or "").strip(),
        "instruction": str(parsed.get("instruction") or "Translate into German.").strip(),
        "natural": str(parsed.get("natural") or "").strip(),
        "bridgeEn": str(parsed.get("bridgeEn") or "").strip(),
        "bridgeTl": str(parsed.get("bridgeTl") or "").strip(),
        "cases": parsed.get("cases") if isinstance(parsed.get("cases"), list) else [],
        "note": str(parsed.get("note") or "").strip(),
    }

def evaluate_response(
    conn: sqlite3.Connection,
    syllabus_id: str,
    prompt_text: str,
    user_response: str,
    slow_pace: bool = True,
    dyslexia_mode: bool = False,
    preferred_role: str | None = None,
    cefr_band: str = "A1",
    consecutive_correct: int = 0,
    consecutive_wrong: int = 0,
    model: str = DEFAULT_MODEL,
    username: str = DEFAULT_ACTOR,
) -> dict[str, Any]:
    syl = fetch_syllabus_item(conn, syllabus_id)
    if not syl or int(syl["Is_Unlocked"]) != 1:
        raise ValueError(f"Syllabus_ID '{syllabus_id}' is not found or not unlocked.")

    lang_ctx = fetch_language_context(conn)
    l1_name = (lang_ctx["mother_tongue"] or {}).get("Language", "Tagalog")
    target = lang_ctx["target_language"] or {}
    l2_label = f"{target.get('Language', 'German')} ({target.get('Status', 'A1-00')})"

    cat_map = fetch_error_categories(conn)
    if not cat_map:
        raise RuntimeError("LG_ErrorCategory has no error categories seeded.")

    recent_error_count = count_recent_errors(conn)

    role_cfg = route_role_and_temperature(
        conn=conn,
        slow_pace=slow_pace,
        dyslexia_mode=dyslexia_mode,
        preferred_role=preferred_role,
        consecutive_correct=consecutive_correct,
        consecutive_wrong=consecutive_wrong,
    )

    system_prompt, user_prompt = build_prompts(
        role_cfg=role_cfg,
        mother_tongue=l1_name,
        target_language_status=l2_label,
        syllabus_item=syl,
        category_names=list(cat_map.keys()),
        prompt_text=prompt_text,
        user_response=user_response,
        dyslexia_mode=dyslexia_mode,
        recent_error_count=recent_error_count,
        cefr_band=cefr_band,
    )

    parsed, eval_ms = call_ollama_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=role_cfg["Temperature_Used"],
        model=model,
    )

    is_target_lang = parsed.get("is_target_language", True)
    if is_target_lang is False or str(is_target_lang).strip().lower() == "false":
        return {
            "non_german": True,
            "message": "You are learning German, not a different language.",
        }

    is_correct = bool(parsed.get("is_correct", False))
    feedback = str(parsed.get("feedback", "Checked.")).strip()
    explainer = "" if is_correct else str(parsed.get("explainer", "")).strip()
    curve_note = str(parsed.get("curve_note", "")).strip()

    raw_errors = [] if is_correct else parsed.get("errors", [])
    if not isinstance(raw_errors, list):
        raw_errors = []

    ts = now_utc8()
    logged_errors: list[dict[str, Any]] = []
    fallback_cat_name = next(iter(cat_map.keys()))

    for err in raw_errors:
        if not isinstance(err, dict):
            continue
        desc = str(err.get("description", "")).strip()
        if not desc:
            continue
        cat_name = str(err.get("category", "")).strip()
        resolved_cat_name = cat_name if cat_name in cat_map else fallback_cat_name
        resolved_cat_id = cat_map[resolved_cat_name]

        row_info = insert_error_log(
            conn=conn,
            error_description=desc,
            error_cat_id=resolved_cat_id,
            role_id=role_cfg["Role_ID"],
            syllabus_id=syllabus_id,
            temperature_used=role_cfg["Temperature_Used"],
            username=username,
            timestamp_utc8=ts,
        )
        row_info["Error_Category"] = resolved_cat_name
        row_info["Role"] = role_cfg["Role"]
        logged_errors.append(row_info)

    if not is_correct and not explainer and logged_errors:
        explainer = logged_errors[0]["Error_Description"]

    updated_status = target.get("Status", "A1-00")
    if is_correct:
        updated_status = advance_target_proficiency(
            conn=conn,
            step=1,
            username=username,
            timestamp_utc8=ts,
        )
    l2_label = f"{target.get('Language', 'German')} ({updated_status})"

    conn.commit()

    return {
        "is_correct": is_correct,
        "active_role": role_cfg["Role"],
        "role_id": role_cfg["Role_ID"],
        "temperature_used": role_cfg["Temperature_Used"],
        "temp_range": f"{float(role_cfg['Min_Temp']):.2f}-{float(role_cfg['Max_Temp']):.2f}",
        "routing_reason": role_cfg["Routing_Reason"],
        "mother_tongue": l1_name,
        "target_language": l2_label,
        "target_status": updated_status,
        "mock_exam_ready": updated_status.endswith("-99"),
        "feedback": feedback,
        "explainer": explainer,
        "curve_note": curve_note,
        "logged_errors": logged_errors,
        "eval_ms": eval_ms,
    }