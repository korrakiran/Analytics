"""Deterministic local-only OpenAI-compatible planner for smoke testing."""

import json

from fastapi import FastAPI

app = FastAPI()


@app.post("/v1/chat/completions")
async def completions(body: dict):
    question = body["messages"][-1]["content"].lower()
    # This fixture recognizes only a few examples; it is not an LLM.
    if "revenue" in question:
        dimensions = []
        if "by region" in question:
            dimensions.append("region")
        if "by product" in question:
            dimensions.append("product")
        plan = {"metric": "revenue", "dimensions": dimensions, "limit": 20}
    elif "orders" in question:
        plan = {"metric": "orders", "dimensions": [], "limit": 20}
    else:
        plan = {"unsupported": True}
    return {
        "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(plan)}}]
    }
