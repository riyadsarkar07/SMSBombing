import requests

from config import Settings

TELEGRAM_API = "https://api.telegram.org/bot%s/%s"


class ApiClient:
    def __init__(self, settings):
        self.base_url = settings.api_base_url
        self.api_key = settings.api_key
        self.session = requests.Session()
        self.headers = {"X-API-Key": self.api_key} if self.api_key else {}

    def create_test_job(self, number, count):
        try:
            response = self.session.post(
                self.base_url + "/test",
                json={"number": number, "count": int(count)},
                headers=self.headers,
                timeout=30,
            )
            return response.json() if response.ok else {"success": False, "detail": response.text[:200]}
        except (requests.RequestException, ValueError):
            return {"success": False, "detail": "could not reach the API"}

    def get_job(self, job_id):
        try:
            response = self.session.get(
                self.base_url + "/status/" + job_id,
                headers=self.headers,
                timeout=15,
            )
            return response.json() if response.ok else None
        except requests.RequestException:
            return None


class TelegramBot:
    def __init__(self, settings):
        self.settings = settings
        self.api = None
        if settings.api_base_url:
            self.api = ApiClient(settings)

    def send_message(self, chat_id, text):
        token = self.settings.telegram_bot_token
        if not token:
            return False
        try:
            response = requests.post(
                TELEGRAM_API % (token, "sendMessage"),
                json={"chat_id": chat_id, "text": text},
                timeout=10,
            )
            return response.ok
        except requests.RequestException:
            return False

    def is_admin(self, user_id):
        if not self.settings.telegram_admin_id:
            return False
        return str(user_id) == str(self.settings.telegram_admin_id)

    def handle_update(self, update):
        message = update.get("message") or update.get("edited_message")
        if not message:
            return
        chat_id = message["chat"]["id"]
        user_id = message.get("from", {}).get("id")
        text = (message.get("text") or "").strip()
        if not text:
            return
        parts = text.split()
        command = parts[0].split("@")[0].lower()
        args = parts[1:]

        if command == "/start":
            self.send_message(chat_id, self._welcome())
        elif command == "/help":
            self.send_message(chat_id, self._help_text())
        elif command == "/ping":
            self.send_message(chat_id, "pong")
        elif command == "/test":
            self._cmd_test(chat_id, user_id, args)
        elif command == "/status":
            self._cmd_status(chat_id, user_id, args)
        else:
            self.send_message(chat_id, "Unknown command. Send /help for available commands.")

    def _cmd_test(self, chat_id, user_id, args):
        if not self.is_admin(user_id):
            self.send_message(chat_id, "Unauthorized: only the configured admin can use this command.")
            return
        if not self.api:
            self.send_message(chat_id, "API_BASE_URL is not configured on the server.")
            return
        if len(args) != 2:
            self.send_message(chat_id, "Usage: /test <phone number> <count>")
            return
        number, count = args[0], args[1]
        if not count.isdigit():
            self.send_message(chat_id, "Count must be a positive integer.")
            return
        result = self.api.create_test_job(number, count)
        if not result:
            self.send_message(chat_id, "Failed to reach the API.")
            return
        if not result.get("success"):
            self.send_message(chat_id, "Error: %s" % result.get("detail", "unknown error"))
            return
        job_id = result.get("job_id", "unknown")
        self.send_message(
            chat_id,
            "Test job created.\njob_id: %s\nrequested: %s\nmode: %s\nstatus: %s\nUse /status %s to check it."
            % (job_id, result.get("requested"), result.get("mode"), result.get("status"), job_id),
        )

    def _cmd_status(self, chat_id, user_id, args):
        if not self.is_admin(user_id):
            self.send_message(chat_id, "Unauthorized: only the configured admin can use this command.")
            return
        if not self.api:
            self.send_message(chat_id, "API_BASE_URL is not configured on the server.")
            return
        if len(args) != 1:
            self.send_message(chat_id, "Usage: /status <job_id>")
            return
        job = self.api.get_job(args[0])
        if not job:
            self.send_message(chat_id, "Failed to reach the API or job not found.")
            return
        self.send_message(
            chat_id,
            "Job %s\nstatus: %s\nprocessed: %d/%d\nsuccess: %d\nfailure: %d\nerror: %s"
            % (
                job.get("job_id"),
                job.get("status"),
                job.get("processed", 0),
                job.get("requested", 0),
                job.get("success", 0),
                job.get("failure", 0),
                job.get("error") or "none",
            ),
        )

    @staticmethod
    def _welcome():
        return (
            "Welcome to the controlled test bot.\n"
            "This bot runs educational SMS/OTP tests against a local mock provider. "
            "No real SMS or OTP is sent to any device.\n"
            "Send /help for available commands."
        )

    @staticmethod
    def _help_text():
        return (
            "/start - welcome message\n"
            "/help - this help text\n"
            "/ping - health check\n"
            "/test <phone number> <count> - create an educational test job (admin only)\n"
            "/status <job_id> - check job status (admin only)"
        )


def run_polling(settings=None):
    settings = settings or Settings()
    bot = TelegramBot(settings)
    token = settings.telegram_bot_token
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is required for polling mode")
    offset = 0
    while True:
        try:
            response = requests.get(
                TELEGRAM_API % (token, "getUpdates"),
                params={"timeout": 30, "offset": offset},
                timeout=40,
            )
            if not response.ok:
                continue
            for update in response.json().get("result", []):
                bot.handle_update(update)
                offset = update["update_id"] + 1
        except requests.RequestException:
            continue


if __name__ == "__main__":
    run_polling()
