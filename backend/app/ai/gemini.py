import logging
from contextlib import contextmanager

from google import genai
from google.genai import types

logger = logging.getLogger("recallai.ai")


class IntelligenceError(Exception):
    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status


@contextmanager
def provider(settings):
    if not settings.gemini_api_key:
        raise IntelligenceError("Set GEMINI_API_KEY in the backend environment and restart RecallAI.")
    try:
        options = types.HttpOptions(timeout=25000, retry_options=types.HttpRetryOptions(
            attempts=2, http_status_codes=[429, 500, 502, 503, 504],
        ))
        with genai.Client(api_key=settings.gemini_api_key.get_secret_value(), http_options=options) as client:
            yield client.models
    except IntelligenceError:
        raise
    except Exception as error:
        status = getattr(error, "code", None)
        logger.warning("Gemini request failed category=%s status=%s", type(error).__name__,
                       status if isinstance(status, int) else "unknown")
        if status == 429:
            raise IntelligenceError("Gemini quota or rate limit reached. Retry later.", 429) from None
        if status in {500, 502, 503, 504}:
            raise IntelligenceError("Gemini is temporarily unavailable. Retry shortly.", 503) from None
        raise IntelligenceError("Gemini request failed. Check backend model access and connectivity.") from None
