from pathlib import Path
import sqlite3
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from lg_api.lg_db_client import (
    DB_PATH,
    DEFAULT_ACTOR,
    fetch_language_context,
    fetch_recent_error_logs,
    fetch_roles,
    fetch_unlocked_syllabus,
    get_connection,
)
from lg_api.lg_evaluator import DEFAULT_MODEL, evaluate_response, generate_next_prompt

from pydantic import BaseModel, Field


class EvaluateRequest(BaseModel):
    syllabus_id: str
    prompt_text: str
    user_response: str
    slow_pace: bool = True
    dyslexia_mode: bool = False
    preferred_role: str | None = None
    cefr_band: str = Field(default="A1", pattern="^(A1|A2|B1|B2|C1|C2)$")
    consecutive_correct: int = Field(default=0, ge=0)
    consecutive_wrong: int = Field(default=0, ge=0)

UI_DIR = Path(__file__).resolve().parent.parent / "lg_ui"

app = FastAPI(
    title="Lenguayuda API",
    description="Local-first, CEFR-aligned language acquisition service.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:8000",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class EvaluateRequest(BaseModel):
    syllabus_id: str
    prompt_text: str
    user_response: str
    slow_pace: bool = True
    dyslexia_mode: bool = False
    preferred_role: str | None = None
    cefr_band: str = Field(default="A1", pattern="^(A1|A2|B1|B2|C1|C2)$")
    consecutive_correct: int = Field(default=0, ge=0)
    consecutive_wrong: int = Field(default=0, ge=0)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "lenguayuda-api",
        "db_ready": DB_PATH.exists(),
        "default_model": DEFAULT_MODEL,
    }


@app.get("/api/state")
def get_state():
    if not DB_PATH.exists():
        raise HTTPException(status_code=503, detail="Database not initialized. Run lg_db/lg_init.py.")

    with get_connection() as conn:
        lang_ctx = fetch_language_context(conn)
        roles = fetch_roles(conn)
        syllabus = fetch_unlocked_syllabus(conn)
        recent_logs = fetch_recent_error_logs(conn, limit=25)

    return {
        "language_context": lang_ctx,
        "roles": roles,
        "unlocked_syllabus": syllabus,
        "recent_error_logs": recent_logs,
    }


@app.post("/api/evaluate")
def post_evaluate(req: EvaluateRequest):
    if not DB_PATH.exists():
        raise HTTPException(status_code=503, detail="Database not initialized. Run lg_db/lg_init.py.")

    try:
        with get_connection() as conn:
            result = evaluate_response(
                    conn=conn,
                    syllabus_id=req.syllabus_id,
                    prompt_text=req.prompt_text,
                    user_response=req.user_response,
                    slow_pace=req.slow_pace,
                    dyslexia_mode=req.dyslexia_mode,
                    preferred_role=req.preferred_role,
                    cefr_band=req.cefr_band.upper(),
                    consecutive_correct=req.consecutive_correct,
                    consecutive_wrong=req.consecutive_wrong,
                )
        if result.get("non_german"):
            raise HTTPException(
                status_code=422,
                detail=result.get("message", "You are learning German, not a different language."),
            )
        return result
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail=f"Database constraint violation: {exc}")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"{type(exc).__name__}: {exc}")


@app.get("/")
def serve_ui():
    index_file = UI_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="UI file lg_ui/index.html not found.")
    return FileResponse(index_file, media_type="text/html; charset=utf-8")

class NextPromptRequest(BaseModel):
    syllabus_id: str
    cefr_band: str = Field(default="A1", pattern="^(A1|A2|B1|B2|C1|C2)$")
    step_index: int = Field(default=0, ge=0)
    seen_prompts: list[str] = Field(default_factory=list)
    recent_introduced: list[str] = Field(default_factory=list)


@app.post("/api/next-prompt")
def post_next_prompt(req: NextPromptRequest):
    if not DB_PATH.exists():
        raise HTTPException(status_code=503, detail="Database not initialized. Run lg_db/lg_init.py.")

    try:
        with get_connection() as conn:
            return generate_next_prompt(
                conn=conn,
                syllabus_id=req.syllabus_id,
                cefr_band=req.cefr_band.upper(),
                step_index=req.step_index,
                seen_prompts=req.seen_prompts,
                recent_introduced=req.recent_introduced,
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"{type(exc).__name__}: {exc}")

app.mount("/ui", StaticFiles(directory=UI_DIR, html=True), name="lg_ui_static")