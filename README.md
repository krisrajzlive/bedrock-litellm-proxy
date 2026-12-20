# Amazon Bedrock behind a LiteLLM proxy, called from a Python Lambda

A small project that sends a prompt to a Python AWS Lambda function, which asks a
model on Amazon Bedrock for an answer. A [LiteLLM](https://docs.litellm.ai/) proxy sits
between the two, so the function never deals with model-specific APIs or AWS keys.

It runs entirely on your machine with Docker. Only the Bedrock calls cost money.

```mermaid
flowchart LR
    client["invoke.py"] -- "prompt" --> fn["Lambda function<br>Python 3.12<br>:9010"]
    fn -- "OpenAI-style request<br>+ proxy key" --> proxy["LiteLLM proxy<br>:4000"]
    proxy -- "signed AWS request" --> bedrock["Amazon Bedrock<br>Nova, Claude, gpt-oss"]
```

## How the LiteLLM proxy helps

**One API for every model.** Nova, Claude and gpt-oss are different model families.
The proxy accepts the same OpenAI-style `/v1/chat/completions` request for all of them
and translates it for Bedrock. [`lambda/handler.py`](lambda/handler.py) has no
model-specific code.

**Switching models is a one-word change.** The function asks for a short name such as
`nova-micro` or `claude`. [`litellm_config.yaml`](litellm_config.yaml) maps each name to a
Bedrock model ID. You can point a name at a newer model without touching the function.

**AWS keys stay in one place.** Only the proxy holds AWS credentials. The function holds
a proxy key, which is useless against your AWS account.

**Easy cost control while learning.** Develop on a cheap model, then run the same request
against a stronger one to compare answers and token usage.

**Room to grow.** LiteLLM can also issue per-user keys, set budgets and rate limits, fall
back to another model on errors, cache answers and record usage. **None of that is set up
here**, and keys and budgets need a database.

| Without the proxy | With the proxy |
|-------------------|----------------|
| Function uses the AWS SDK and Bedrock request formats | Function sends one HTTP request |
| Function needs AWS permission to call Bedrock | Function needs only the proxy key |
| Model IDs live in application code | Model IDs live in one config file |
| Limits and logging are built into each caller | One place to add them |

The proxy is not free of trade-offs: it is one more service to run, and in AWS it needs a
server to run on. With a single caller and a single model, calling Bedrock directly is simpler.

## What you need

- Docker Desktop
- Python 3 (only for `invoke.py`, no packages needed)
- AWS credentials with access to Amazon Bedrock. This project was built on a Udacity AWS lab account.

## Set up and run

1. Clone the repository and create your settings file:

```powershell
git clone https://github.com/krisrajzlive/bedrock-litellm-lambda.git
```

```powershell
cd bedrock-litellm-lambda
```

```powershell
Copy-Item .env.example .env
```

2. Fill in `.env`:

| Setting | Value |
|---------|-------|
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` | From the lab's "Cloud Access" panel |
| `AWS_REGION_NAME` | `us-east-1` |
| `LITELLM_MASTER_KEY` | A long random string you make up, starting with `sk-` |

`.env` is listed in `.gitignore`. Never commit it.

3. Start both containers:

```powershell
docker compose up -d --force-recreate
```

4. Wait about a minute for the proxy to start, then ask something:

```powershell
python invoke.py "What is AWS Lambda?"
```

5. Pick another model:

```powershell
python invoke.py "What is AWS Lambda?" claude
```

6. Stop everything:

```powershell
docker compose down
```

## Models

| Name | Bedrock model | Use for |
|------|---------------|---------|
| `nova-micro` (default) | Amazon Nova Micro | Development, lowest cost |
| `nova-lite` | Amazon Nova Lite | Low cost |
| `gpt-oss` | OpenAI gpt-oss 20B | Low cost, open weights |
| `claude-haiku` | Claude Haiku 4.5 | Better answers, mid cost |
| `claude` | Claude Sonnet 4.5 | Best answers here, highest cost |

All five answered on the lab account used for this project. Llama 3.1 8B and Mistral 7B
were refused there as "Legacy", so an older model is not always a safer choice.

To add a model, copy an entry in `litellm_config.yaml`, change `model_name` and `model`,
and run `docker compose up -d --force-recreate`.

## The function

Request:

```json
{ "prompt": "What is AWS Lambda?", "model": "nova-micro", "max_tokens": 300 }
```

Only `prompt` is required. The function also accepts the same JSON as the `body` of an
HTTP event (API Gateway or a Function URL).

Response:

```json
{
  "statusCode": 200,
  "headers": { "Content-Type": "application/json" },
  "body": "{\"model\": \"nova-micro\", \"answer\": \"...\", \"usage\": {}}"
}
```

| Status | Meaning |
|--------|---------|
| 200 | Answer returned |
| 400 | Missing prompt, invalid JSON, or unknown model name |
| 502 | The function cannot reach the proxy |
| Other | Passed through from the proxy |

The local Lambda emulator handles one request at a time. Parallel calls crash it.

## Calling the proxy without the function

Any OpenAI-compatible client can use the proxy at `http://localhost:4000`. In PowerShell,
with your key from `.env`:

```powershell
$key = (Select-String -Path .env -Pattern '^LITELLM_MASTER_KEY=(.+)$').Matches.Groups[1].Value
```

```powershell
Invoke-RestMethod http://localhost:4000/v1/chat/completions -Method Post -ContentType 'application/json' -Headers @{ Authorization = "Bearer $key" } -Body '{"model":"nova-micro","messages":[{"role":"user","content":"Hello"}],"max_tokens":100}'
```

## Files

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Runs the proxy and the Lambda emulator |
| `litellm_config.yaml` | Model names, Bedrock model IDs, proxy key setting |
| `lambda/handler.py` | The Lambda function, standard library only |
| `invoke.py` | Sends a test prompt to the local function |
| `.env.example` | Template for your settings |
| [`DEPLOYMENT.md`](DEPLOYMENT.md) | Plan for running this in AWS |

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Expired token error | Lab keys are temporary. Paste new values into `.env`, then `docker compose up -d --force-recreate`. A plain restart does not reload `.env` |
| `Cannot reach LiteLLM proxy` | The proxy is still starting. Wait a minute, or check `docker compose logs litellm` |
| `Invalid model name` | The name is not in `litellm_config.yaml`, or the proxy was not recreated after you edited it |
| "Legacy ... Access denied" | Choose a different model |
| Port already in use | Change the left-hand port in `docker-compose.yml`, and `URL` in `invoke.py` if you moved 9010 |

## Cost and security

- The function caps each answer at 1000 tokens (300 by default). Calls made straight to
  the proxy are not capped.
- Watch the lab's budget display.
- Both ports accept connections from your own machine only.
- The function uses the proxy's master key, which is fine locally. A shared deployment
  should give each caller its own key.
- The Compose file uses the `latest` LiteLLM image. Pin a version before relying on it.

## Status

Runs locally. It is not deployed to AWS yet; see [`DEPLOYMENT.md`](DEPLOYMENT.md).
