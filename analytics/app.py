"""HTTP entry point for the analytics graph."""

import asyncio
import os
import secrets
from contextlib import asynccontextmanager

import asyncpg
import httpx
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from analytics.workflow import run_analysis

MAX_INFLIGHT = int(os.getenv("MAX_INFLIGHT", "16"))
DEADLINE_SECONDS = float(os.getenv("DEADLINE_SECONDS", "15"))


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    tenant: str = Field(min_length=1, max_length=128)
    question: str = Field(min_length=1, max_length=1000)


@asynccontextmanager
async def lifespan(app: FastAPI):
    key = os.environ["ANALYTICS_API_KEY"]
    if not key.strip() or MAX_INFLIGHT < 1 or DEADLINE_SECONDS <= 0:
        raise RuntimeError("Invalid API key or limits")
    app.state.key = key
    app.state.active = 0
    app.state.pool = await asyncpg.create_pool(
        os.environ["DATABASE_URL"],
        min_size=1,
        max_size=MAX_INFLIGHT,
        command_timeout=DEADLINE_SECONDS,
    )
    app.state.model = httpx.AsyncClient(
        base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1/").rstrip("/")
        + "/",
        headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
        timeout=DEADLINE_SECONDS,
        trust_env=False,
    )
    try:
        yield
    finally:
        await app.state.model.aclose()
        await app.state.pool.close()


app = FastAPI(lifespan=lifespan, redirect_slashes=False)


@app.get("/live")
async def live():
    return {"ok": True}


@app.get("/ready")
async def ready():
    try:
        async with asyncio.timeout(3):
            async with app.state.pool.acquire() as conn:
                await conn.fetchval(
                    "SELECT tenant_id, order_date, region, product, revenue, orders FROM analytics_sales LIMIT 0"
                )
    except (TimeoutError, asyncpg.PostgresError, OSError):
        raise HTTPException(503, "Database unavailable") from None
    return {"ok": True}


@app.post("/query")
async def query(request: QueryRequest, authorization: str = Header(default="")):
    expected = "Bearer " + app.state.key
    if not secrets.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(401, "Invalid credentials")
    if app.state.active >= MAX_INFLIGHT:
        raise HTTPException(429, "Too many requests")
    app.state.active += 1
    try:
        async with asyncio.timeout(DEADLINE_SECONDS):
            return await run_analysis(
                request.question, request.tenant, app.state.pool, app.state.model
            )
    except (TimeoutError, httpx.TimeoutException):
        raise HTTPException(504, "Request timed out") from None
    except (httpx.HTTPError, asyncpg.PostgresError, OSError):
        raise HTTPException(503, "Dependency unavailable") from None
    finally:
        app.state.active -= 1
