"""Query the local Compose stack using only the Python standard library."""
import json
import os
from urllib.request import Request, urlopen

request = Request(
    "http://127.0.0.1:8005/query",
    data=json.dumps({"tenant": "acme", "question": "What is total revenue?"}).encode(),
    headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + os.getenv("ANALYTICS_API_KEY", "local-analytics-key"),
    },
    method="POST",
)
with urlopen(request, timeout=20) as response:
    print(json.dumps(json.load(response), indent=2))
