import json
import os
import random
import time

from providers.base import BaseProvider, ProviderResult


class MockProvider(BaseProvider):
    name = "mock"

    def __init__(self, settings):
        self.settings = settings
        self._user_agents = self._load_user_agents()

    @staticmethod
    def _load_user_agents():
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "useragent.json",
        )
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
            agents = data.get("user_agent", [])
            return agents if isinstance(agents, list) else []
        except (OSError, ValueError, json.JSONDecodeError):
            return []

    def _random_user_agent(self):
        if self._user_agents:
            return random.choice(self._user_agents)
        return "MockAgent/1.0"

    @staticmethod
    def _simulate_gateway():
        return random.choice(
            [
                ("mock-sms-gateway-a", 200, "OTP queued for delivery"),
                ("mock-sms-gateway-b", 202, "request accepted"),
                ("mock-email-gateway-c", 200, "message accepted"),
            ]
        )

    def validate_target(self, target):
        if not target:
            return False, "target is required"
        allowed = set("0123456789+- ")
        if any(ch not in allowed for ch in target):
            return False, "target contains invalid characters"
        digits = [ch for ch in target if ch.isdigit()]
        if len(digits) < self.settings.phone_min_digits:
            return False, "target must contain at least %d digits" % self.settings.phone_min_digits
        if len(digits) > self.settings.phone_max_digits:
            return False, "target must contain at most %d digits" % self.settings.phone_max_digits
        return True, ""

    def send_request(self, target):
        start = time.time()
        latency = random.uniform(
            self.settings.mock_latency_min, self.settings.mock_latency_max
        )
        time.sleep(latency)
        elapsed_ms = int((time.time() - start) * 1000)
        roll = random.random()
        if roll < self.settings.mock_timeout_rate:
            return ProviderResult(
                self.name,
                target,
                False,
                408,
                elapsed_ms,
                "request timed out (simulated)",
                {"user_agent": self._random_user_agent()},
            )
        if roll < self.settings.mock_timeout_rate + self.settings.mock_failure_rate:
            return ProviderResult(
                self.name,
                target,
                False,
                500,
                elapsed_ms,
                "provider returned an error (simulated)",
                {"user_agent": self._random_user_agent()},
            )
        gateway, status_code, message = self._simulate_gateway()
        return ProviderResult(
            gateway,
            target,
            True,
            status_code,
            elapsed_ms,
            message,
            {"user_agent": self._random_user_agent()},
        )
