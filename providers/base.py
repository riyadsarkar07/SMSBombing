from abc import ABC, abstractmethod


class ProviderResult:
    def __init__(self, provider_name, target, success, status_code, latency_ms, message, meta=None):
        self.provider_name = provider_name
        self.target = target
        self.success = success
        self.status_code = status_code
        self.latency_ms = latency_ms
        self.message = message
        self.meta = meta or {}

    def to_dict(self):
        return {
            "provider": self.provider_name,
            "target": self.target,
            "success": self.success,
            "status_code": self.status_code,
            "latency_ms": self.latency_ms,
            "message": self.message,
            "meta": self.meta,
        }


class BaseProvider(ABC):
    name = "base"

    @abstractmethod
    def validate_target(self, target):
        pass

    @abstractmethod
    def send_request(self, target):
        pass
