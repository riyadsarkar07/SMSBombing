# bomber_API

A small, lightweight FastAPI application for **controlled, educational SMS/OTP
testing**. It is a safe rework of the original `bomber_API` project: the actual
test engine runs against a **local mock provider** and never contacts real
third-party SMS/OTP endpoints. No real SMS or OTP is ever sent to any device.

## Project description

`bomber_API` exposes a small JSON API that lets you submit "test jobs" against
a phone number. Each job simulates a provider round-trip (latency, success,
failure, timeout) and records the outcome. The simulator is fully configurable
through environment variables, and the provider layer is pluggable so an
authorized test provider can be added later without changing the API.

## Features

- FastAPI-based JSON API with clean endpoints (`/`, `/health`, `/help`, `/test`, `/status/{job_id}`)
- Pluggable provider interface with a built-in **mock provider** (default, no real traffic)
- Lightweight job system with `queued/running/completed/failed` states
- Request validation: phone format, test count, maximum test count
- Optional API-key authentication
- Per-IP rate limiting and per-IP cooldown between jobs
- Optional Telegram bot (webhook or polling) that talks to the API
- Works as a normal Uvicorn process (Heroku) and as a Vercel Function
- No infinite loops, no permanent workers, no background process dependency by default

## Architecture

```
API (main.py)
  → Job Manager (jobs.py)
      → Provider Interface (providers/base.py)
          → Mock Provider (providers/mock_provider.py)
              → Result (success/failure/timeout, status code, latency)
      → Logs / status responses
```

- `config.py` - environment-driven settings
- `security.py` - API-key verification and rate limiting
- `jobs.py` - in-memory job store (documented limitation below)
- `providers/` - `BaseProvider` interface + `MockProvider`
- `engine.py` - runs a job through a provider
- `smsbomber.py` - backward-compatible wrapper exposing the old `Bomber.startBombing()` API (safe mock behavior)
- `telegram_bot.py` - Telegram client and command handlers

## Local installation

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

## Environment variables

Copy `.env.example` to `.env` and adjust values. The app reads `.env`
automatically if present; environment variables always take precedence.

```bash
cp .env.example .env
```

| Variable | Default | Description |
| --- | --- | --- |
| `APP_ENV` | `development` | Runtime environment label |
| `LOG_LEVEL` | `info` | Logging level |
| `API_KEY` | *(empty)* | Optional shared secret; when set, all test/status endpoints require it |
| `MAX_TEST_COUNT` | `10` | Maximum test count accepted per job |
| `DEFAULT_TEST_COUNT` | `5` | Count used when none is supplied |
| `PHONE_MIN_DIGITS` | `10` | Minimum digits in the target number |
| `PHONE_MAX_DIGITS` | `15` | Maximum digits in the target number |
| `RATE_LIMIT_PER_MINUTE` | `5` | Max test submissions per client IP per minute |
| `COOLDOWN_SECONDS` | `30` | Min seconds between jobs from the same client IP |
| `PROVIDER` | `mock` | Provider name (`mock` is the only built-in) |
| `MOCK_FAILURE_RATE` | `0.1` | Mock probability of a failed response |
| `MOCK_TIMEOUT_RATE` | `0.05` | Mock probability of a timeout response |
| `MOCK_LATENCY_MIN` | `0.05` | Mock minimum latency (seconds) |
| `MOCK_LATENCY_MAX` | `0.3` | Mock maximum latency (seconds) |
| `ASYNC_JOBS` | `false` | `false` runs jobs synchronously (serverless-safe); `true` uses FastAPI background tasks |
| `TELEGRAM_BOT_TOKEN` | *(empty)* | Bot token from BotFather |
| `TELEGRAM_ADMIN_ID` | *(empty)* | Numeric Telegram user ID allowed to use `/test` and `/status` |
| `API_BASE_URL` | *(empty)* | Public base URL of the API the bot should call |
| `TELEGRAM_WEBHOOK_SECRET` | *(empty)* | Secret header value protecting the webhook endpoint |

## Running locally

```bash
uvicorn main:app --host 0.0.0.0 --port 5000
```

With API key authentication:

```bash
API_KEY=my-secret uvicorn main:app --host 0.0.0.0 --port 5000
```

The interactive API docs are available at `http://localhost:5000/docs`.

## Telegram bot setup

1. Open Telegram, talk to [BotFather](https://t.me/BotFather), run `/newbot`,
   and copy the token it gives you.
2. Get your numeric user ID (e.g. with the `@userinfobot` bot).
3. Set the environment variables:

```bash
TELEGRAM_BOT_TOKEN=123456:ABC-DEF-your-token
TELEGRAM_ADMIN_ID=987654321
API_BASE_URL=https://your-api.example.com
```

4. Choose one mode:

**Webhook mode** (recommended for Vercel). Set the webhook to point at the
`/telegram/webhook` endpoint of the deployed API:

```bash
curl -s -X POST "https://api.telegram.org/bot<TOKEN>/setWebhook" \
  -d "url=https://your-api.vercel.app/telegram/webhook"
```

Set `TELEGRAM_WEBHOOK_SECRET` on the server and send the same value in the
`X-Telegram-Webhook-Secret` header (configured automatically when using
`setWebhook` with `secret_token`).

**Polling mode** (local only; keeps a long-lived process):

```bash
python telegram_bot.py
```

Bot commands:

| Command | Description |
| --- | --- |
| `/start` | Welcome message |
| `/help` | List of commands |
| `/ping` | Health check |
| `/test <phone> <count>` | Create an educational test job (admin only) |
| `/status <job_id>` | Show job status (admin only) |

## Vercel deployment

The app uses FastAPI, which Vercel detects automatically from `main.py`
(top-level `app`) and `requirements.txt`. `vercel.json` is provided to set the
function duration and exclude tests from the bundle.

1. Push the repository to GitHub.
2. Import the repository in the Vercel dashboard (Framework Preset:
   Other / Python — auto-detection works too).
3. Add the environment variables from `.env.example` in Project Settings →
   Environment Variables. Required at minimum:

```bash
API_KEY=your-random-secret
MAX_TEST_COUNT=10
RATE_LIMIT_PER_MINUTE=5
COOLDOWN_SECONDS=30
PROVIDER=mock
ASYNC_JOBS=false
TELEGRAM_BOT_TOKEN=your-bot-token
TELEGRAM_ADMIN_ID=your-user-id
API_BASE_URL=https://your-project.vercel.app
TELEGRAM_WEBHOOK_SECRET=your-random-secret
```

4. Deploy. Example without CLI:

```bash
npx vercel --prod
```

Note: with `ASYNC_JOBS=false` (default) jobs run synchronously inside the
request, which is safe on serverless. The job store is **in-memory**, so on
serverless each warm instance keeps its own jobs and status may not be
available after the instance is recycled. For multi-instance persistence, add
an external key-value store (e.g. Vercel KV / Upstash Redis) behind the
`JobManager` interface and set the corresponding environment variables there.

## API endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | Service info |
| `GET` | `/health` | Health check |
| `GET` | `/help` | Endpoint help and limits |
| `POST` | `/test` | Create a test job (JSON body `{ "number": "...", "count": n }`) |
| `GET` | `/test` | Create a test job via query params |
| `GET` | `/status/{job_id}` | Job status and per-request results |
| `GET` | `/bomb` | Deprecated alias of `/test` (kept for compatibility) |
| `POST` | `/telegram/webhook` | Telegram update webhook |

When `API_KEY` is configured, protected endpoints require it via the
`X-API-Key` header or the `api_key` query parameter.

## Example requests

```bash
curl http://localhost:5000/health
```

```bash
curl -X POST http://localhost:5000/test \
  -H "X-API-Key: my-secret" \
  -H "Content-Type: application/json" \
  -d '{"number":"01700000000","count":5}'
```

```bash
curl http://localhost:5000/status/<job_id> -H "X-API-Key: my-secret"
```

Response from `/test`:

```json
{
  "success": true,
  "job_id": "1a2b3c4d5e6f",
  "mode": "educational_mock",
  "requested": 5,
  "status": "completed"
}
```

## Security notes

- Secrets are read from environment variables only; never hardcode tokens.
- `.env` is ignored by git and must never be committed.
- Do not commit the Telegram bot token, API keys, or provider credentials.
- Error messages are sanitized and never include stack traces or secrets.
- Rate limiting and cooldowns are applied per client IP to prevent abuse.
- Set `API_KEY` to a long random value in any public deployment.

## Educational-use limitation

This project exists solely to demonstrate API design, background job
management, rate limiting, provider abstraction, and serverless deployment in
an educational context. It uses a **mock provider** and does not send real
SMS/OTP messages. Do not use this code to spam, harass, flood, or attack any
person or service. Unauthorized use against real third-party services may
violate their terms of service and applicable laws.
