import base64
import importlib
import logging
import os
import random
import time
import uuid
from typing import Any

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv()


class SessionRequest(BaseModel):
    user_name: str = Field(default="test-user", min_length=1, max_length=64)


class SessionResponse(BaseModel):
    appId: str
    channelName: str
    uid: int
    rtcToken: str
    expiresAt: int


class StartAgentRequest(BaseModel):
    channelName: str = Field(min_length=3, max_length=128)
    uid: int


class StartAgentResponse(BaseModel):
    ok: bool
    agentId: str | None = None
    raw: dict[str, Any]


class StopAgentRequest(BaseModel):
    agentId: str = Field(min_length=1)


def _get_env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _require_env(*names: str) -> None:
    missing = [name for name in names if not _get_env(name)]
    if missing:
        joined = ", ".join(missing)
        raise HTTPException(
            status_code=500,
            detail=f"Missing required environment variables: {joined}",
        )


def _require_real_env(name: str) -> str:
    value = _get_env(name)
    placeholders = {"__FILL_YOUR_PRIMARY_CERTIFICATE__", "your_value_here", "xxx"}
    if not value or value in placeholders:
        raise HTTPException(
            status_code=500,
            detail=f"Environment variable {name} is not configured with a real value.",
        )
    return value


def _parse_cors_origins(raw: str) -> list[str]:
    value = raw.strip()
    if not value:
        return ["*"]
    if value == "*":
        return ["*"]
    return [origin.strip() for origin in value.split(",") if origin.strip()]


def _safe_json(response: httpx.Response) -> dict[str, Any]:
    try:
        data = response.json()
        if isinstance(data, dict):
            return data
        return {"data": data}
    except ValueError:
        return {"text": response.text[:2000]}


def _build_rtc_token(channel_name: str, uid: int, expires_at: int) -> str:
    app_id = _require_real_env("AGORA_APP_ID")
    app_certificate = _require_real_env("AGORA_APP_CERTIFICATE")
    _require_env("AGORA_APP_ID", "AGORA_APP_CERTIFICATE")

    module = importlib.import_module("agora_token_builder")
    role = getattr(module, "Role_Publisher", getattr(module, "RolePublisher", 1))

    # Support common versions of the token builder package.
    candidates: list[tuple[Any, list[tuple[Any, ...]]]] = []

    builder2 = getattr(module, "RtcTokenBuilder2", None)
    if builder2 is not None:
        for method_name in ("build_token_with_uid", "buildTokenWithUid"):
            method = getattr(builder2, method_name, None)
            if method is None:
                continue
            candidates.append(
                (
                    method,
                    [
                        (
                            app_id,
                            app_certificate,
                            channel_name,
                            uid,
                            role,
                            expires_at,
                            expires_at,
                        ),
                        (app_id, app_certificate, channel_name, uid, role, expires_at),
                    ],
                )
            )

    builder1 = getattr(module, "RtcTokenBuilder", None)
    if builder1 is not None:
        for method_name in ("buildTokenWithUid", "build_token_with_uid"):
            method = getattr(builder1, method_name, None)
            if method is None:
                continue
            candidates.append(
                (
                    method,
                    [
                        (app_id, app_certificate, channel_name, uid, role, expires_at),
                    ],
                )
            )

    errors: list[str] = []
    for method, arg_options in candidates:
        for args in arg_options:
            try:
                token = method(*args)
                if token:
                    return token
            except TypeError as exc:
                errors.append(f"{method.__qualname__}: {exc}")

    joined = " | ".join(errors) if errors else "No supported builder methods found"
    raise RuntimeError(
        "Failed to generate RTC token. "
        "Install a compatible `agora-token-builder` package. "
        f"Details: {joined}"
    )


def _build_basic_auth_header(customer_id: str, customer_secret: str) -> str:
    raw = f"{customer_id}:{customer_secret}".encode("utf-8")
    encoded = base64.b64encode(raw).decode("utf-8")
    return f"Basic {encoded}"


def _build_agora_auth_header() -> str:
    token = _get_env("AGORA_REST_AUTH_TOKEN")
    if token:
        return f"agora token={token}"

    customer_id = _get_env("AGORA_CUSTOMER_ID")
    customer_secret = _get_env("AGORA_CUSTOMER_SECRET")
    if customer_id and customer_secret:
        return _build_basic_auth_header(customer_id, customer_secret)

    raise HTTPException(
        status_code=500,
        detail=(
            "Missing Agora REST auth. Set AGORA_REST_AUTH_TOKEN, or set both "
            "AGORA_CUSTOMER_ID and AGORA_CUSTOMER_SECRET."
        ),
    )


def _build_convo_api_url(path: str) -> str:
    base_url = _get_env(
        "AGORA_CONVO_API_BASE_URL",
        "https://api.agora.io/api/conversational-ai-agent/v2/projects",
    )
    return f"{base_url.rstrip('/')}/{_get_env('AGORA_APP_ID')}/{path.lstrip('/')}"


def _generate_channel_name() -> str:
    return f"demo-{uuid.uuid4().hex[:8]}"


def _generate_uid() -> int:
    return random.randint(10000, 999999999)


LOG_LEVEL = _get_env("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("agora-demo")

app = FastAPI(title="Agora Agent Studio Demo API")

cors_origins = _parse_cors_origins(_get_env("FRONTEND_ORIGIN", "*"))
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, bool]:
    return {"ok": True}


@app.post("/session", response_model=SessionResponse)
async def create_session(payload: SessionRequest) -> SessionResponse:
    _require_env("AGORA_APP_ID", "AGORA_APP_CERTIFICATE")

    channel_name = _generate_channel_name()
    uid = _generate_uid()
    expires_at = int(time.time()) + int(_get_env("RTC_TOKEN_EXPIRE_SECONDS", "3600"))

    try:
        rtc_token = _build_rtc_token(channel_name=channel_name, uid=uid, expires_at=expires_at)
    except Exception as exc:
        logger.exception("Failed to generate RTC token")
        raise HTTPException(status_code=500, detail=f"RTC token generation failed: {exc}") from exc

    logger.info(
        "Session created user=%s channel=%s uid=%s expires_at=%s",
        payload.user_name,
        channel_name,
        uid,
        expires_at,
    )
    return SessionResponse(
        appId=_get_env("AGORA_APP_ID"),
        channelName=channel_name,
        uid=uid,
        rtcToken=rtc_token,
        expiresAt=expires_at,
    )


@app.post("/start-agent", response_model=StartAgentResponse)
async def start_agent(payload: StartAgentRequest) -> StartAgentResponse:
    _require_env(
        "AGORA_APP_ID",
        "AGORA_APP_CERTIFICATE",
        "AGORA_PIPELINE_ID",
    )

    agent_name_prefix = _get_env("AGORA_AGENT_NAME", "demo-agent")
    pipeline_id = _get_env("AGORA_PIPELINE_ID")

    agent_uid = _generate_uid()
    token_expires_at = int(time.time()) + int(_get_env("RTC_TOKEN_EXPIRE_SECONDS", "3600"))
    try:
        token = _build_rtc_token(
            channel_name=payload.channelName,
            uid=agent_uid,
            expires_at=token_expires_at,
        )
    except Exception as exc:
        logger.exception("Failed to generate agent RTC token")
        raise HTTPException(
            status_code=500,
            detail=f"Agent RTC token generation failed: {exc}",
        ) from exc

    body = {
        "name": f"{agent_name_prefix}-{uuid.uuid4().hex[:8]}",
        "pipeline_id": pipeline_id,
        "properties": {
            "channel": payload.channelName,
            "token": token,
            "agent_rtc_uid": str(agent_uid),
            "remote_rtc_uids": [str(payload.uid)],
            "idle_timeout": int(_get_env("AGORA_AGENT_IDLE_TIMEOUT", "120")),
        },
    }

    url = _build_convo_api_url("join")
    headers = {
        "Authorization": _build_agora_auth_header(),
        "Content-Type": "application/json",
    }

    logger.info("Starting agent via Agora API url=%s channel=%s", url, payload.channelName)
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, headers=headers, json=body)

    raw = _safe_json(response)
    if response.status_code >= 400:
        logger.error(
            "Start agent failed status=%s body=%s",
            response.status_code,
            raw,
        )
        raise HTTPException(
            status_code=502,
            detail={
                "message": "Agora start agent request failed",
                "status": response.status_code,
                "raw": raw,
            },
        )

    agent_id = (
        raw.get("agent_id")
        or raw.get("agentId")
        or raw.get("id")
        or raw.get("agent", {}).get("id")
    )
    logger.info("Agent started channel=%s agent_id=%s", payload.channelName, agent_id)
    return StartAgentResponse(ok=True, agentId=agent_id, raw=raw)


@app.post("/stop-agent")
async def stop_agent(payload: StopAgentRequest) -> dict[str, Any]:
    _require_env("AGORA_APP_ID")

    url = _build_convo_api_url(f"agents/{payload.agentId}/leave")
    headers = {
        "Authorization": _build_agora_auth_header(),
    }

    logger.info("Stopping agent agent_id=%s", payload.agentId)
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(url, headers=headers)

    if response.status_code >= 400:
        raw = _safe_json(response)
        logger.error("Stop agent failed status=%s body=%s", response.status_code, raw)
        raise HTTPException(
            status_code=502,
            detail={
                "message": "Agora stop agent request failed",
                "status": response.status_code,
                "raw": raw,
            },
        )

    return {"ok": True}
