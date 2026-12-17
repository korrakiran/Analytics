"""Verify the local API with two seeded tenants and an unsupported question."""

import json
import os
from urllib.request import Request, urlopen


def query(tenant, question):
    request = Request(
        "http://127.0.0.1:8005/query",
        data=json.dumps({"tenant": tenant, "question": question}).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer "
            + os.getenv("ANALYTICS_API_KEY", "local-analytics-key"),
        },
        method="POST",
    )
    with urlopen(request, timeout=20) as response:
        return json.load(response)


if __name__ == "__main__":
    a = query("acme", "What is total revenue?")
    b = query("other", "What is total revenue?")
    unsupported = query("acme", "What is the weather?")
    assert a["status"] == "ok" and float(a["rows"][0]["revenue"]) == 2500
    assert b["status"] == "ok" and float(b["rows"][0]["revenue"]) == 99999
    assert unsupported["status"] == "unsupported"
    print(json.dumps({"acme": a, "other": b, "unsupported": unsupported}, indent=2))
