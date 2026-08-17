from providers.base import BaseProvider, ProviderResult
from providers.mock_provider import MockProvider


def create_provider(name, settings):
    if name == "mock":
        return MockProvider(settings)
    raise ValueError("unknown provider: %s" % name)
