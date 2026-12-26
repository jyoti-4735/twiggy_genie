import copy
import json
import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app import models
from app.agent.genie import Genie, new_state
from app.agent.llm import LLM, LLMError
from app.api.deps import DB, CurrentUser
from app.core.db import SessionLocal

router = APIRouter(prefix="/api/chat", tags=["genie"])


class ChatMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


def get_llm():
    return LLM()


@router.post("")
async def chat(body: ChatMessage, user: CurrentUser, db: DB, llm=Depends(get_llm),
               creds: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    """Server-sent events: tool_call, tool_result, message, cart, done, error."""
    row = db.get(models.ChatSession, user.id)
    state = copy.deepcopy(row.state) if row else new_state()

    async def events():
        genie = Genie(llm, user, creds.credentials, state)
        try:
            async for event in genie.run(body.message):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except LLMError as exc:
            yield f"data: {json.dumps({'type': 'error', 'text': str(exc)})}\n\n"
        except Exception:  # the stream has started, so report inside it
            logging.getLogger(__name__).exception("chat turn failed")
            text = "Something went wrong. Please try again."
            yield f"data: {json.dumps({'type': 'error', 'text': text})}\n\n"
        finally:
            with SessionLocal() as session:
                session.merge(models.ChatSession(user_id=user.id, state=state))
                session.commit()

    return StreamingResponse(events(), media_type="text/event-stream")


@router.delete("", status_code=204)
def reset(user: CurrentUser, db: DB):
    row = db.get(models.ChatSession, user.id)
    if row:
        db.delete(row)
        db.commit()
