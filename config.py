import os


def load_dotenv(path=".env"):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            if key and key not in os.environ:
                os.environ[key] = value


load_dotenv()


class Settings:
    def __init__(self) -> None:
        self.app_env = os.getenv("APP_ENV", "development")
        self.log_level = os.getenv("LOG_LEVEL", "info").upper()

        self.api_key = os.getenv("API_KEY", "").strip()

        self.max_test_count = self._int_env("MAX_TEST_COUNT", 10)
        self.default_test_count = self._int_env("DEFAULT_TEST_COUNT", 5)
        self.phone_min_digits = self._int_env("PHONE_MIN_DIGITS", 10)
        self.phone_max_digits = self._int_env("PHONE_MAX_DIGITS", 15)

        self.rate_limit_per_minute = self._int_env("RATE_LIMIT_PER_MINUTE", 5)
        self.cooldown_seconds = self._int_env("COOLDOWN_SECONDS", 30)

        self.provider = os.getenv("PROVIDER", "mock").strip().lower()
        self.mock_failure_rate = self._float_env("MOCK_FAILURE_RATE", 0.1)
        self.mock_timeout_rate = self._float_env("MOCK_TIMEOUT_RATE", 0.05)
        self.mock_latency_min = self._float_env("MOCK_LATENCY_MIN", 0.05)
        self.mock_latency_max = self._float_env("MOCK_LATENCY_MAX", 0.3)

        self.async_jobs = os.getenv("ASYNC_JOBS", "false").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )

        self.telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        self.telegram_admin_id = os.getenv("TELEGRAM_ADMIN_ID", "").strip()
        self.api_base_url = os.getenv("API_BASE_URL", "").strip().rstrip("/")
        self.telegram_webhook_secret = os.getenv("TELEGRAM_WEBHOOK_SECRET", "").strip()

    @staticmethod
    def _int_env(name, default):
        try:
            return int(os.getenv(name, default))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _float_env(name, default):
        try:
            return float(os.getenv(name, default))
        except (TypeError, ValueError):
            return default
