"""Call the local Lambda container: python invoke.py "your question" [model]"""

import json
import sys
import urllib.request

URL = "http://localhost:9010/2015-03-31/functions/function/invocations"


def main():
    event = {"prompt": sys.argv[1] if len(sys.argv) > 1 else "Say hello in one sentence."}
    if len(sys.argv) > 2:
        event["model"] = sys.argv[2]
    request = urllib.request.Request(URL, data=json.dumps(event).encode("utf-8"))
    with urllib.request.urlopen(request, timeout=90) as reply:
        result = json.load(reply)
    if "body" in result:
        print(result["statusCode"], json.dumps(json.loads(result["body"]), indent=2))
    else:
        print(json.dumps(result, indent=2))  # unhandled Lambda error


if __name__ == "__main__":
    main()
