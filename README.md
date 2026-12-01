# Forward Defuser

Every family chat group has one: a viral forward claiming hot water cures cancer, or that
UNESCO named a national anthem the best in the world. Correcting it bluntly starts a family
fight. Ignoring it lets misinformation spread.

Forward Defuser is an AI agent built with [Strands Agents](https://strandsagents.com) on
Amazon Bedrock. Paste a forward and it:

1. Splits the message into separate, checkable claims.
2. Researches each claim with live encyclopedia lookups before judging.
3. Gives each claim a verdict (TRUE, FALSE, MISLEADING, UNVERIFIED) with sources.
4. Writes a short, warm reply you can send back to the family group: firm on facts,
   kind to the elder who sent it.

## How it works (no tech degree needed)

![How it works](docs/how-it-works.png)

## Architecture

```
Browser ──> Lambda function URL ──> AWS Lambda (Python 3.12, arm64)
                                        │
                                        ├── Strands Agent ──> Amazon Bedrock (Nova 2 Lite)
                                        └── Tools: search_encyclopedia, read_article (Wikipedia API)
```

- **Strands Agents**: agent loop, tool calling and structured output (Pydantic `DefuseReport`).
- **Amazon Bedrock**: Amazon Nova 2 Lite via a global inference profile (set `MODEL_ID` to swap models).
- **AWS Lambda + function URL**: serverless hosting for both the web page and the API.

## Run locally

```bash
uv sync
AWS_PROFILE=<your-profile> uv run cli.py samples/hot_water.txt
```

## Deploy

```bash
AWS_PROFILE=<your-profile> AWS_REGION=us-east-1 ./deploy.sh
```

Prints the public URL. Uses Amazon Nova by default, which needs no extra model access form.

## What's next

- Accept screenshots of forwards (Bedrock image input) since most forwards are images.
- Add fact-checking sources beyond the encyclopedia (official health and government sites).
- A chat-app bot that replies in the group directly, with the user's approval.

## Architecture

![Architecture](docs/architecture.png)

## Screenshots

![Paste a forward](docs/1-paste-forward.jpg)
![Verdicts per claim](docs/2-verdicts.jpg)
![Reply for the family group](docs/3-family-reply.jpg)
