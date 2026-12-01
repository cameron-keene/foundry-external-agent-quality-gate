from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from app.config import settings
from app.graph import agent
from app.models import ChatRequest, ChatResponse, DemoRole
from app.tracing import genai_messages, prompt_fingerprint, span

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"

app = FastAPI(title="External Agent Quality Gate", version="0.1.0")
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
FastAPIInstrumentor.instrument_app(app)


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "mode": "cloud" if settings.cloud_enabled else "local"}


def resolve_role(
    demo_role: DemoRole | None,
    principal_header: str | None,
    *,
    demo_header_enabled: bool,
    trusted_app_service_claims: bool,
) -> DemoRole:
    if demo_header_enabled:
        return demo_role or "junior"
    if not trusted_app_service_claims or not principal_header:
        raise HTTPException(
            status_code=401,
            detail="An authenticated role claim is required.",
        )
    try:
        principal = json.loads(base64.b64decode(principal_header).decode("utf-8"))
        claims = principal.get("claims", [])
        roles = {
            str(claim.get("val", "")).casefold()
            for claim in claims
            if str(claim.get("typ", "")).casefold() in {"roles", "role"}
        }
    except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=401, detail="Invalid authenticated principal.") from exc
    return "senior" if "demo.senior" in roles else "junior"


@app.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    demo_role: Annotated[DemoRole | None, Header(alias="X-Demo-Role")] = None,
    principal_header: Annotated[str | None, Header(alias="X-MS-CLIENT-PRINCIPAL")] = None,
) -> ChatResponse:
    role = resolve_role(
        demo_role,
        principal_header,
        demo_header_enabled=settings.demo_role_header_enabled,
        trusted_app_service_claims=settings.trusted_app_service_claims,
    )
    with span(
        f"invoke_agent {settings.otel_agent_id}",
        {
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.id": settings.otel_agent_id,
            "gen_ai.agent.name": settings.otel_agent_id,
            "demo.role": role,
            "demo.prompt_fingerprint": prompt_fingerprint(request.message),
            "demo.history_count": len(request.history),
        },
    ):
        result = await agent.ainvoke(
            {
                "message": request.message,
                "history": [message.model_dump() for message in request.history],
                "role": role,
            }
        )
        if settings.capture_message_content:
            active = trace.get_current_span()
            active.set_attribute(
                "gen_ai.input.messages",
                genai_messages(
                    [(m.role, m.content) for m in request.history] + [("user", request.message)]
                ),
            )
            active.set_attribute(
                "gen_ai.output.messages",
                genai_messages([("assistant", result["answer"])], finish_reason="stop"),
            )
    return ChatResponse(
        answer=result["answer"],
        intent=result["intent"],
        citations=result.get("citations", []),
        escalated=result.get("escalated", False),
        mode="cloud" if settings.cloud_enabled else "local",
    )
