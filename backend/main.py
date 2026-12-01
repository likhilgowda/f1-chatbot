import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.chat_engine import answer_question, extract_event, extract_year
from backend.f1_data import get_driver_laps, get_fastest_drivers
from backend.knowledge import search_knowledge

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _resolve_chats_file() -> Path:
    if os.getenv("VERCEL") or os.getenv("VERCEL_ENV"):
        return Path(tempfile.gettempdir()) / "chats.json"
    local_file = PROJECT_ROOT / "data" / "chats.json"
    try:
        local_file.parent.mkdir(parents=True, exist_ok=True)
        return local_file
    except OSError:
        return Path(tempfile.gettempdir()) / "chats.json"


CHATS_FILE = _resolve_chats_file()

app = FastAPI(
    title="F1 Knowledge Chatbot API",
    description="Formula 1 RAG Chatbot powered by FastF1 telemetry, FIA rules knowledge base, and Gemini API.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    chat_id: str | None = None
    year: int = Field(default=2023, ge=2018, le=2026)


class NewChatRequest(BaseModel):
    title: str | None = None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_chats() -> dict[str, dict[str, Any]]:
    if not CHATS_FILE.exists():
        return {}
    try:
        with CHATS_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_chats(chats: dict[str, dict[str, Any]]) -> None:
    with CHATS_FILE.open("w", encoding="utf-8") as f:
        json.dump(chats, f, indent=2, ensure_ascii=False)


def _create_chat_record(title: str = "New F1 Chat") -> dict[str, Any]:
    now = _now_iso()
    chat_id = str(uuid.uuid4())[:8]
    return {
        "chat_id": chat_id,
        "title": title,
        "created_at": now,
        "updated_at": now,
        "messages": [],
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/chats")
def list_chats() -> dict[str, Any]:
    chats = _load_chats()
    items = [
        {
            "chat_id": c["chat_id"],
            "title": c.get("title", "F1 Chat"),
            "created_at": c.get("created_at"),
            "updated_at": c.get("updated_at"),
            "message_count": len(c.get("messages", [])),
        }
        for c in chats.values()
    ]
    items.sort(key=lambda x: x.get("updated_at") or "", reverse=True)
    return {"chats": items}


@app.post("/api/chat/new")
def create_new_chat(req: NewChatRequest | None = None) -> dict[str, Any]:
    chats = _load_chats()
    title = (req.title.strip() if req and req.title else "") or "New F1 Chat"
    chat = _create_chat_record(title=title)
    chats[chat["chat_id"]] = chat
    _save_chats(chats)
    return chat


@app.get("/api/chat/{chat_id}")
def get_chat_history(chat_id: str) -> dict[str, Any]:
    chats = _load_chats()
    if chat_id not in chats:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chats[chat_id]


@app.delete("/api/chat/{chat_id}")
def delete_chat(chat_id: str) -> dict[str, Any]:
    chats = _load_chats()
    if chat_id not in chats:
        raise HTTPException(status_code=404, detail="Chat not found")
    del chats[chat_id]
    _save_chats(chats)
    return {"deleted": True, "chat_id": chat_id}


@app.post("/api/chat")
def post_chat(req: ChatRequest) -> dict[str, Any]:
    chats = _load_chats()
    chat_id = req.chat_id
    if not chat_id or chat_id not in chats:
        new_chat = _create_chat_record()
        if chat_id:
            new_chat["chat_id"] = chat_id
        chats[new_chat["chat_id"]] = new_chat
        chat_id = new_chat["chat_id"]

    chat = chats[chat_id]
    user_msg = {
        "id": str(uuid.uuid4())[:8],
        "role": "user",
        "content": req.message,
        "timestamp": _now_iso(),
    }
    chat["messages"].append(user_msg)

    if len(chat["messages"]) == 1 or chat.get("title") == "New F1 Chat":
        clean_title = req.message.strip().replace("\n", " ")
        chat["title"] = clean_title[:48] + ("..." if len(clean_title) > 48 else "")

    # Find most recent event/year from prior messages for follow-up context
    fallback_event = None
    effective_year = req.year
    for prev in reversed(chat["messages"][:-1]):
        prev_text = prev.get("content", "")
        if fallback_event is None:
            fallback_event = extract_event(prev_text)
        if prev.get("role") == "user":
            yr_found = extract_year(prev_text, default_year=0)
            if yr_found:
                effective_year = yr_found
                break

    result = answer_question(req.message, year=effective_year, fallback_event=fallback_event)

    bot_msg = {
        "id": str(uuid.uuid4())[:8],
        "role": "assistant",
        "content": result["answer_text"],
        "table_data": result["table_data"],
        "chart_data": result["chart_data"],
        "highlights": result.get("highlights", []),
        "sources": result["sources"],
        "question_type": result["question_type"],
        "timestamp": _now_iso(),
    }
    chat["messages"].append(bot_msg)
    chat["updated_at"] = _now_iso()
    _save_chats(chats)

    return {
        "chat_id": chat_id,
        "title": chat["title"],
        **result,
    }


@app.get("/api/stats/fastest")
def api_fastest(
    year: int = Query(default=2023, ge=2018, le=2026),
    event: str = Query(default="Austrian GP"),
    session: str = Query(default="Q"),
    limit: int = Query(default=5, ge=1, le=20),
) -> dict[str, Any]:
    try:
        return get_fastest_drivers(year=year, event=event, session_type=session, limit=limit)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to load FastF1 data: {exc}") from exc


@app.get("/api/stats/laps")
def api_laps(
    year: int = Query(default=2023, ge=2018, le=2026),
    event: str = Query(default="Austrian GP"),
    session: str = Query(default="R"),
    driver: str = Query(default="VER"),
) -> dict[str, Any]:
    try:
        return get_driver_laps(year=year, event=event, session_type=session, driver=driver)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to load FastF1 laps: {exc}") from exc


@app.get("/api/knowledge")
def api_knowledge(
    query: str = Query(..., min_length=1),
    limit: int = Query(default=5, ge=1, le=20),
) -> dict[str, Any]:
    return search_knowledge(query=query, limit=limit)


if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=False)
