"""
GET /api/session/{session_id}
  - Return full session JSON for the frontend
  - Also accepts POST for session creation
"""

import logging
import uuid
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from session_store import get_session, save_session

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# POST /api/session/create  —  create a new session
# ---------------------------------------------------------------------------

@router.post("/session/create")
async def create_session():
    """
    Create a new blank session. Returns the session_id for all subsequent calls.
    """
    session_id = str(uuid.uuid4())
    now = time.time()

    initial_data = {
        "status": "created",
        "created_at": now,
        "resume_data": None,
        "resume_filename": None,
        "interview_type": None,
        "difficulty": None,
        "language": None,
        "questions": [],
        "tavus_persona_id": None,
        "tavus_conversation_id": None,
        "conversation_url": None,
        "turns": [],
        "emotion_snapshots": [],
        "start_time": None,
        "end_time": None,
        "report": None,
    }

    save_session(session_id, initial_data)
    logger.info("Session created: %s", session_id)

    return {
        "session_id": session_id,
        "created_at": now,
        "status": "created",
    }


# ---------------------------------------------------------------------------
# GET /api/session/{session_id}
# ---------------------------------------------------------------------------

@router.get("/session/{session_id}")
async def get_session_endpoint(session_id: str):
    """
    Return the full session state for a given session_id.
    The frontend polls this to track progress/readiness.
    """
    session = get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=404,
            detail=f"Session '{session_id}' not found or has expired.",
        )
    return {"session_id": session_id, **session}


# ---------------------------------------------------------------------------
# POST /api/save-emotion-snapshots  (convenience batch endpoint)
# ---------------------------------------------------------------------------

class EmotionBatchRequest(BaseModel):
    session_id: str
    snapshots: list[dict]


@router.post("/save-emotion-snapshots")
async def save_emotion_snapshots(body: EmotionBatchRequest):
    """
    Append a batch of emotion snapshots to the session.
    Called periodically from the frontend during the interview (~every 5 seconds).
    """
    session = get_session(body.session_id)
    if session is None:
        raise HTTPException(404, f"Session '{body.session_id}' not found or expired.")

    existing: list = session.get("emotion_snapshots", [])
    existing.extend(body.snapshots)

    from session_store import update_session
    update_session(body.session_id, "emotion_snapshots", existing)

    logger.debug(
        "Saved %d emotion snapshots for session %s (total %d).",
        len(body.snapshots),
        body.session_id,
        len(existing),
    )

    return {"ok": True, "total_snapshots": len(existing)}
