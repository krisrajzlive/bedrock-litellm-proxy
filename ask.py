"""Ask a Bedrock model through the local LiteLLM proxy.

    python ask.py "your question" [model]
"""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

URL = "http://localhost:4000/v1/chat/completions"


def proxy_key():
    env_file = Path(__file__).with_name(".env")
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == "LITELLM_MASTER_KEY":
            return value.strip().strip("\"'")
    sys.exit("LITELLM_MASTER_KEY is missing from .env")


def main():
    if len(sys.argv) < 2:
        sys.exit('Usage: python ask.py "your question" [model]')
    body = {
        "model": sys.argv[2] if len(sys.argv) > 2 else "nova-micro",
        "messages": [{"role": "user", "content": sys.argv[1]}],
        "max_tokens": 500,
    }
    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {proxy_key()}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as reply:
            result = json.load(reply)
    except urllib.error.HTTPError as error:
        sys.exit(f"Proxy returned {error.code}: {error.read().decode('utf-8', 'replace')[:500]}")
    except OSError as error:
        sys.exit(f"Cannot reach the proxy at {URL}. Is it running? ({error})")

    # Models can return characters the Windows console cannot show
    sys.stdout.reconfigure(errors="replace")
    print(result["choices"][0]["message"]["content"])


if __name__ == "__main__":
    main()
