import os
import uuid
from typing import Dict

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from dotenv import load_dotenv

from agent import SurveyAgent

load_dotenv()

app = FastAPI(title="Survey AI Agent", description="網頁版問卷 AI Agent")
app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")

sessions: Dict[str, SurveyAgent] = {}


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    completed: bool


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    return templates.TemplateResponse("index.html", {"request": {}})


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    session_id = request.session_id or str(uuid.uuid4())
    if session_id not in sessions:
        try:
            sessions[session_id] = SurveyAgent()
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    agent = sessions[session_id]
    if not agent.state.history:
        reply = agent.start_survey()
    else:
        reply = agent.handle_user_input(request.message)

    return ChatResponse(reply=reply, session_id=session_id, completed=agent.state.completed)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

