"""Lambda function that sends a prompt to Bedrock through the LiteLLM proxy.

Uses only the standard library, so there is nothing to package or install.
"""

import base64
import json
import os
import urllib.error
import urllib.request

BASE_URL = os.environ.get("LITELLM_BASE_URL", "http://localhost:4000").rstrip("/")
API_KEY = os.environ.get("LITELLM_API_KEY", "")
DEFAULT_MODEL = os.environ.get("MODEL", "nova-micro")
MAX_TOKENS_LIMIT = 1000  # upper bound per request, to protect the lab credit


def _response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _payload(event):
    """Accept a direct invoke ({"prompt": ...}) or an HTTP event with a JSON body."""
    if "body" not in event:
        return event
    body = event["body"] or "{}"
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    return json.loads(body)


def lambda_handler(event, context):
    try:
        payload = _payload(event)
        prompt = payload.get("prompt")
        model = payload.get("model") or DEFAULT_MODEL
        max_tokens = int(payload.get("max_tokens", 300))
    except (ValueError, TypeError, AttributeError):
        return _response(400, {"error": "Request must be a JSON object"})

    if not isinstance(prompt, str) or not prompt.strip():
        return _response(400, {"error": "'prompt' is required"})

    request = urllib.request.Request(
        f"{BASE_URL}/v1/chat/completions",
        data=json.dumps(
            {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max(1, min(max_tokens, MAX_TOKENS_LIMIT)),
            }
        ).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as reply:
            result = json.load(reply)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:500]
        return _response(error.code, {"error": detail})
    except (urllib.error.URLError, TimeoutError) as error:
        return _response(502, {"error": f"Cannot reach LiteLLM proxy: {error}"})

    return _response(
        200,
        {
            "model": model,
            "answer": result["choices"][0]["message"].get("content"),
            "usage": result.get("usage"),
        },
    )
