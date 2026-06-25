import os
import uuid
from typing import Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from agent import SurveyAgent

load_dotenv()

app = FastAPI(title="Survey AI Agent", description="網頁版問卷 AI Agent")

sessions: Dict[str, SurveyAgent] = {}


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str = ""


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    completed: bool


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    html_path = os.path.join(os.path.dirname(__file__), "templates", "index.html")
    with open(html_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    session_id = request.session_id or str(uuid.uuid4())
    if session_id not in sessions:
        try:
            sessions[session_id] = SurveyAgent()
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    agent = sessions[session_id]
    if not agent.state.history or request.message.strip() in {"", "START_SURVEY"}:
        reply = agent.start_survey()
    else:
        reply = agent.handle_user_input(request.message)

    return ChatResponse(reply=reply, session_id=session_id, completed=agent.state.completed)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

