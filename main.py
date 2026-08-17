from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request
from pydantic import BaseModel

from config import Settings
from engine import TestEngine
from jobs import JobManager
from providers import create_provider
from security import RateLimiter
from telegram_bot import TelegramBot

settings = Settings()
job_manager = JobManager()
provider = create_provider(settings.provider, settings)
engine = TestEngine(settings, job_manager, provider)
rate_limiter = RateLimiter(settings.rate_limit_per_minute, 60)
cooldown_limiter = RateLimiter(1, settings.cooldown_seconds)
telegram_bot = TelegramBot(settings)

app = FastAPI(
    title="bomber_API",
    version="2.0.0",
    description="Controlled educational SMS/OTP test API running on a mock provider.",
)


class TestRequest(BaseModel):
    number: str
    count: int | None = None


def verify_api_key(
    x_api_key: str = Header(default=""),
    api_key: str = Query(default=""),
):
    if settings.api_key and x_api_key != settings.api_key and api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="invalid or missing API key")
    return True


def client_ip(request: Request):
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def validate_target(target):
    if not target:
        raise HTTPException(status_code=400, detail="'number' is required")
    ok, error = provider.validate_target(target)
    if not ok:
        raise HTTPException(status_code=400, detail=error)


def validate_count(count):
    if count is None:
        return settings.default_test_count
    try:
        count = int(count)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="count must be an integer")
    if count < 1:
        raise HTTPException(status_code=400, detail="count must be at least 1")
    if count > settings.max_test_count:
        raise HTTPException(
            status_code=400,
            detail="count exceeds maximum of %d" % settings.max_test_count,
        )
    return count


def submit_test(request, number, count, background_tasks):
    target = number.strip()
    validate_target(target)
    count = validate_count(count)

    ip = client_ip(request)
    if not rate_limiter.allow(ip):
        raise HTTPException(status_code=429, detail="rate limit exceeded, try again later")
    if not cooldown_limiter.allow("job:" + ip):
        raise HTTPException(
            status_code=429,
            detail="a test job is still cooling down, wait %d seconds" % settings.cooldown_seconds,
        )

    job = job_manager.create_job(target, count, provider.name)
    if settings.async_jobs:
        background_tasks.add_task(engine.run_job, job)
    else:
        engine.run_job(job)
    return {
        "success": True,
        "job_id": job.job_id,
        "mode": "educational_mock",
        "requested": count,
        "status": job.status,
    }


@app.get("/")
def home():
    return {
        "service": "bomber_API",
        "version": app.version,
        "mode": "educational mock testing - no real SMS/OTP is sent",
        "help": "/help",
        "health": "/health",
    }


@app.get("/health")
def health():
    return {"status": "ok", "provider": provider.name}


@app.get("/help")
def help_endpoint():
    return {
        "mode": "educational mock provider - no real SMS/OTP is sent to any device",
        "endpoints": {
            "GET /": "service info",
            "GET /health": "health check",
            "GET /help": "this help",
            "POST /test": "create a test job, JSON body {number, count}",
            "GET /test": "create a test job via query params ?number=&count=",
            "GET /status/{job_id}": "job status and results",
            "GET /bomb": "deprecated alias of /test",
            "POST /telegram/webhook": "telegram update webhook",
        },
        "auth": "send header X-API-Key or query ?api_key= when API_KEY is configured",
        "limits": {
            "max_test_count": settings.max_test_count,
            "rate_limit_per_minute": settings.rate_limit_per_minute,
            "cooldown_seconds": settings.cooldown_seconds,
        },
    }


@app.post("/test", dependencies=[Depends(verify_api_key)])
def create_test_job(request: Request, body: TestRequest, background_tasks: BackgroundTasks):
    return submit_test(request, body.number, body.count, background_tasks)


@app.get("/test", dependencies=[Depends(verify_api_key)])
def create_test_job_get(
    request: Request,
    number: str = "",
    count: int | None = Query(default=None),
    background_tasks: BackgroundTasks = None,
):
    return submit_test(request, number, count, background_tasks)


@app.get("/bomb", dependencies=[Depends(verify_api_key)])
def bomb_legacy(
    request: Request,
    number: str = "",
    noOfMsg: int | None = Query(default=None),
    background_tasks: BackgroundTasks = None,
):
    return submit_test(request, number, noOfMsg, background_tasks)


@app.get("/status/{job_id}", dependencies=[Depends(verify_api_key)])
def get_job_status(job_id: str):
    job = job_manager.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return job.to_dict()


@app.post("/telegram/webhook")
async def telegram_webhook(request: Request):
    secret = request.headers.get("X-Telegram-Webhook-Secret", "")
    if settings.telegram_webhook_secret and secret != settings.telegram_webhook_secret:
        raise HTTPException(status_code=401, detail="invalid webhook secret")
    update = await request.json()
    telegram_bot.handle_update(update)
    return {"ok": True}
