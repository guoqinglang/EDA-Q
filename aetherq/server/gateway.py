# QuantumClaw Gateway — 中枢网关（FastAPI + WebSocket）

import asyncio
import json
import uuid
from typing import Optional

from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse

from aetherq import config
from aetherq.shared.api import (
    ChatRequest,
    ChatChunk,
    SessionCreate,
    SessionInfo,
    HeartbeatStatus,
    MessageRole,
)
from aetherq.agents.orchestrator import Orchestrator
from aetherq.server import memory, hands, skills_loader, heartbeat as hb

config.ensure_dirs()

app = FastAPI(
    title="AetherQ Gateway",
    description="量子科技自主科研 AI 中台 · 服务端",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 内存会话（生产环境改用 Redis）
sessions: dict[str, dict] = {}
orchestrator = Orchestrator()


@app.get("/health")
def health():
    return {"status": "ok", "service": "AetherQ Gateway"}


@app.post("/api/v1/sessions", response_model=SessionInfo)
def create_session(body: Optional[SessionCreate] = None):
    sid = str(uuid.uuid4())
    project_id = body.project_id if body else None
    now = __import__("datetime").datetime.utcnow().isoformat() + "Z"
    sessions[sid] = {"project_id": project_id, "created_at": now}
    return SessionInfo(session_id=sid, project_id=sessions[sid]["project_id"], created_at=now)


@app.post("/api/v1/chat")
async def chat(req: ChatRequest):
    session_id = req.session_id or str(uuid.uuid4())
    if session_id not in sessions:
        sessions[session_id] = {"project_id": None, "created_at": __import__("datetime").datetime.utcnow().isoformat() + "Z"}

    ctx = {"project_id": sessions[session_id].get("project_id")}
    from aetherq.shared.api import ChatMessage
    messages = [ChatMessage(role=MessageRole.USER, content=req.message)]

    async def stream():
        async for chunk in orchestrator.respond(messages, ctx):
            yield f"data: {json.dumps(ChatChunk(type='content', data=chunk, session_id=session_id).model_dump())}\n\n"
        yield f"data: {json.dumps(ChatChunk(type='done', session_id=session_id).model_dump())}\n\n"

    if req.stream:
        return StreamingResponse(stream(), media_type="text/event-stream")
    # 非流式：收集后一次返回
    full = []
    async for c in orchestrator.respond(messages, ctx):
        full.append(c)
    return {"content": "".join(full), "session_id": session_id}


@app.websocket(config.GATEWAY_WS_PATH)
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            raw = await ws.receive_text()
            data = json.loads(raw)
            msg = data.get("message", "")
            session_id = data.get("session_id") or str(uuid.uuid4())
            if session_id not in sessions:
                sessions[session_id] = {"project_id": data.get("project_id"), "created_at": __import__("datetime").datetime.utcnow().isoformat() + "Z"}
            ctx = {"project_id": sessions[session_id].get("project_id")}
            from aetherq.shared.api import ChatMessage
            messages = [ChatMessage(role=MessageRole.USER, content=msg)]
            async for chunk in orchestrator.respond(messages, ctx):
                await ws.send_text(json.dumps(ChatChunk(type="content", data=chunk, session_id=session_id).model_dump()))
            await ws.send_text(json.dumps(ChatChunk(type="done", session_id=session_id).model_dump()))
    except WebSocketDisconnect:
        pass


@app.get("/api/v1/heartbeat", response_model=HeartbeatStatus)
def get_heartbeat():
    return HeartbeatStatus(
        level="realtime",
        interval_minutes=config.HEARTBEAT_INTERVAL_MINUTES,
        last_run=None,
        next_run=None,
    )


@app.get("/api/v1/knowledge/search")
def knowledge_search(q: str = ""):
    # 占位：后续接向量/图谱
    return {"query": q, "results": []}


@app.get("/api/v1/skills")
def list_skills_api():
    return {"skills": skills_loader.list_skills()}


@app.get("/api/v1/tools")
def list_tools_api():
    return {"tools": hands.list_tools()}


# AetherQ Web 客户端（表现层）
_web_dir = Path(__file__).resolve().parent.parent / "client" / "web"


@app.get("/")
async def serve_web_client():
    """根路径返回 AetherQ Web 客户端"""
    index = _web_dir / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"service": "AetherQ Gateway", "docs": "/docs", "api": "/api/v1"}


@app.get("/client")
async def serve_web_client_alt():
    return await serve_web_client()


def run_gateway(host: Optional[str] = None, port: Optional[int] = None):
    import uvicorn
    uvicorn.run(
        "aetherq.server.gateway:app",
        host=host or config.GATEWAY_HOST,
        port=port or config.GATEWAY_PORT,
        reload=False,
    )


if __name__ == "__main__":
    run_gateway()
