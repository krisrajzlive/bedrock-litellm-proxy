# Amazon Bedrock models behind a LiteLLM proxy

A small project that sends a question from a Python script to a model on Amazon Bedrock,
through a [LiteLLM](https://docs.litellm.ai/) proxy. You pick the model with a command
line argument, and the script never deals with model-specific APIs or AWS keys.
The same proxy also serves local [Ollama](https://ollama.com/) models, and a
[LangChain](#with-langchain) script combines the two.

The proxy runs on your machine with Docker. Only the Bedrock calls cost money.

```mermaid
flowchart LR
    script["ask.py<br>ask_langchain.py"] -- "OpenAI-style request<br>+ proxy key" --> proxy["LiteLLM proxy<br>localhost:4000"]
    proxy -- "signed AWS request" --> bedrock["Amazon Bedrock<br>Nova, Claude, gpt-oss"]
    proxy -- "local request, optional" --> ollama["Ollama on your computer<br>Qwen, Llama"]
```

## How the LiteLLM proxy helps

**One API for every model.** Nova, Claude and gpt-oss are different model families.
The proxy accepts the same OpenAI-style `/v1/chat/completions` request for all of them
and translates it for Bedrock. Local Ollama models answer the same request too.
[`ask.py`](ask.py) has no model-specific code and needs no SDK.

**Switching models is a one-word change.** You ask for a short name such as `nova-micro`
or `claude`. [`litellm_config.yaml`](litellm_config.yaml) maps each name to a Bedrock
or Ollama model. You can point a name at a newer model without touching any code.

**AWS keys stay in one place.** Only the proxy signs requests with your AWS credentials.
An application that calls the proxy needs only the proxy key, which is useless against
your AWS account.

**Easy cost control while learning.** Develop on a cheap model, then ask a stronger one
the same question to compare the answers.

**Room to grow.** LiteLLM can also issue per-user keys, set budgets and rate limits, fall
back to another model on errors, cache answers and record usage. **None of that is set up
here**, and keys and budgets need a database.

| Calling Bedrock directly | Calling through the proxy |
|--------------------------|---------------------------|
| Application uses the AWS SDK and Bedrock request formats | Application sends one HTTP request |
| Every application needs AWS credentials | Applications need only the proxy key |
| Model IDs live in application code | Model IDs live in one config file |
| Limits and logging are built into each caller | One place to add them |

The proxy is not free of trade-offs: it is one more service to run. With a single script
and a single model, calling Bedrock directly is simpler.

## What you need

- Docker Desktop
- Python 3 (`ask.py` needs no packages; the [LangChain script](#with-langchain) needs two)
- AWS credentials with access to Amazon Bedrock. This project was built on a Udacity AWS lab account.
- Optional: [Ollama](https://ollama.com/), for the local models. The LangChain script uses one by default.

## Set up and run

1. Clone the repository and create your settings file:

```powershell
git clone https://github.com/krisrajzlive/bedrock-litellm-proxy.git
```

```powershell
cd bedrock-litellm-proxy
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

3. Start the proxy:

```powershell
docker compose up -d --force-recreate
```

4. Wait about a minute for the proxy to start, then ask something:

```powershell
python ask.py "What is Amazon Bedrock?"
```

5. Stop the proxy:

```powershell
docker compose down
```

## Choosing a model

Add the model name after the question. Without one, `ask.py` uses `nova-micro`.

```powershell
python ask.py "What is Amazon Bedrock?" claude
```

| Name | Bedrock model | Use for |
|------|---------------|---------|
| `nova-micro` (default) | Amazon Nova Micro | Development, lowest cost |
| `nova-lite` | Amazon Nova Lite | Low cost |
| `gpt-oss` | OpenAI gpt-oss 20B | Low cost, open weights |
| `claude-haiku` | Claude Haiku 4.5 | Better answers, mid cost |
| `claude` | Claude Sonnet 4.5 | Best answers here, highest cost |
| `ollama-qwen` | Qwen 2.5 0.5B, local | Free, very small, rougher answers |
| `ollama-llama` | Llama 3.2 3B, local | Free, better answers, slower |

The two `ollama-` names need Ollama running, with the models pulled
(`ollama pull qwen2.5:0.5b` and `ollama pull llama3.2:3b`).

All five Bedrock models answered on the lab account used for this project. Llama 3.1 8B and Mistral 7B
were refused there as "Legacy", so an older model is not always a safer choice.

To add a model, copy an entry in `litellm_config.yaml`, change `model_name` and `model`,
and run `docker compose up -d --force-recreate`.

## With LangChain

[`ask_langchain.py`](ask_langchain.py) sends the same kind of question through the same
proxy, using [LangChain](https://docs.langchain.com/). It chains two steps: a Bedrock model
answers the question, then a local [Ollama](https://ollama.com/) model summarises that answer.
The same proxy serves both.

The summary step needs Ollama running on your computer, with the model pulled once:

```powershell
ollama pull qwen2.5:0.5b
```

Without Ollama, give a Bedrock model as the summary model (see below).

Install LangChain in a virtual environment, once:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
```

Then, with the proxy running:

```powershell
.\.venv\Scripts\python ask_langchain.py "What is Amazon Bedrock?"
```

The second argument picks the answering model, and the third picks the summary model:

```powershell
.\.venv\Scripts\python ask_langchain.py "What is Amazon Bedrock?" claude-haiku ollama-llama
```

```powershell
.\.venv\Scripts\python ask_langchain.py "What is Amazon Bedrock?" nova-micro nova-micro
```

| Local name | Ollama model | On the computer used here (no NVIDIA GPU) |
|------------|--------------|-------------------------------------------|
| `ollama-qwen` (default for summaries) | `qwen2.5:0.5b` | Summary in about 1 s once loaded, rougher quality |
| `ollama-llama` | `llama3.2:3b` | About 4 s once loaded, better quality |

The first call after a few idle minutes is slower, because Ollama has to load the model again.
Local models cost nothing, but they are not automatically faster: a Nova Micro summary on
Bedrock took about 1 s.

### LiteLLM proxy or LangChain?

They sit at different layers and work together.

| | LiteLLM proxy | LangChain |
|---|---|---|
| What it is | A running service | A library inside your code |
| Question it answers | How do I reach this model, and with whose keys? | What should my app do with the model? |
| Where AWS keys live | In the proxy | With your app, if it calls Bedrock directly |
| Good at | Shared access, key control, budgets, fallbacks | Chaining steps, tools, agents, retrieval |

For a single question and answer, the proxy is enough. LangChain earns its place once
there are several steps, tools or documents involved.

The script uses `ChatOpenAI` because the proxy speaks the OpenAI request format; the models
run on Bedrock or Ollama, not on OpenAI. `ChatOpenAI` may drop model-specific response fields. If you need
them, LangChain recommends the `langchain-litellm` package.

## Calling the proxy from other code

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
| `ask.py` | Sends a question to the proxy and prints the answer |
| `ask_langchain.py` | LangChain version: Bedrock answers, Ollama summarises |
| `requirements.txt` | Packages for the LangChain script |
| `docker-compose.yml` | Runs the proxy |
| `litellm_config.yaml` | Model names, the Bedrock and Ollama models behind them, proxy key setting |
| `.env.example` | Template for your settings |

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Expired token error | Lab keys are temporary. Paste new values into `.env`, then `docker compose up -d --force-recreate`. A plain restart does not reload `.env` |
| `Cannot reach the proxy` | The proxy is still starting. Wait a minute, or check `docker compose logs litellm` |
| `Invalid model name` | The name is not in `litellm_config.yaml`, or the proxy was not recreated after you edited it |
| "Legacy ... Access denied" | Choose a different model |
| An `ollama-` model fails to connect or is not found | Start Ollama and pull the model, or name a Bedrock model instead |
| Port already in use | Change the left-hand port in `docker-compose.yml`, and the address in `ask.py` and `ask_langchain.py` |

## Cost and security

- Both scripts cap each model reply at 500 tokens. Other callers of the proxy are not capped.
- Watch the lab's budget display.
- The proxy accepts connections from your own machine only.
- Both scripts use the proxy's master key, which is fine locally. A shared proxy should give
  each caller its own key.
- The Compose file uses the `latest` LiteLLM image. Pin a version before relying on it.
