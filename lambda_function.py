"""Lambda entry point behind a function URL: GET serves the page, POST defuses a forward."""

import base64
import json
from pathlib import Path

from defuser import defuse

PAGE = (Path(__file__).parent / "index.html").read_text()


def handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    if method == "GET":
        return {"statusCode": 200, "headers": {"content-type": "text/html"}, "body": PAGE}
    body = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()
    forward = (json.loads(body).get("forward") or "").strip()[:4000]
    if not forward:
        return {"statusCode": 400, "body": json.dumps({"error": "Paste a forward first."})}
    # Quiet handler: no streaming output into Lambda logs.
    report = defuse(forward, callback_handler=lambda **_: None)
    return {
        "statusCode": 200,
        "headers": {"content-type": "application/json"},
        "body": report.model_dump_json(),
    }
